package main

import (
	"bytes"
	"context"
	"crypto/subtle"
	"crypto/tls"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"html/template"
	"io"
	"mime"
	"net"
	"net/http"
	"net/url"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"
)

//go:embed web/*
var files embed.FS

var index = template.Must(template.ParseFS(files, "web/index.html"))

const (
	maxRequest  = 64 << 10
	maxResponse = 1 << 20
	maxTurns    = 15
	maxTurn     = 8192
	maxTotal    = 12 << 10
)

type message struct {
	Role string `json:"role"`
	Text string `json:"content"`
}

type backend struct {
	endpoint, key, model string
	client               *http.Client
}

func newClient() *http.Client {
	return &http.Client{
		Timeout: 125 * time.Second,
		Transport: &http.Transport{
			// Intentionally no ProxyFromEnvironment for either mode.
			DialContext:         (&net.Dialer{Timeout: 7 * time.Second, KeepAlive: 20 * time.Second}).DialContext,
			TLSClientConfig:     &tls.Config{MinVersion: tls.VersionTLS12},
			TLSHandshakeTimeout: 7 * time.Second, MaxIdleConns: 4,
			IdleConnTimeout: 30 * time.Second, MaxResponseHeaderBytes: 32 << 10,
		},
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
}

func onlineBackend(address, model, key string, c *http.Client) (backend, error) {
	u, err := url.Parse(address)
	if err != nil || u.Scheme != "https" || u.Hostname() == "" || u.User != nil ||
		u.Opaque != "" || u.RawQuery != "" || u.ForceQuery || strings.Contains(address, "#") ||
		u.RawPath != "" || !strings.HasSuffix(u.Path, "/chat/completions") {
		return backend{}, errors.New("在线端点必须是完整 HTTPS /…/chat/completions，不得含凭据、查询或片段")
	}
	if strings.TrimSpace(model) == "" || len(model) > 200 || strings.ContainsFunc(model, unicode.IsControl) ||
		strings.TrimSpace(key) == "" || len(key) > 4096 || strings.ContainsFunc(key, func(r rune) bool { return r < 33 || r > 126 }) {
		return backend{}, errors.New("在线模式需要模型标识和 VOID_API_KEY 环境变量")
	}
	return backend{endpoint: u.String(), key: key, model: model, client: c}, nil
}

func (b backend) answer(ctx context.Context, msgs []message, rejectTruncated bool) (string, error) {
	body, err := json.Marshal(struct {
		Model     string    `json:"model"`
		Messages  []message `json:"messages"`
		Stream    bool      `json:"stream"`
		MaxTokens int       `json:"max_tokens"`
	}{b.model, msgs, false, 512})
	if err != nil {
		return "", errors.New("无法编码这次对话")
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, b.endpoint, bytes.NewReader(body))
	if err != nil {
		return "", errors.New("推理服务配置无效")
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+b.key)
	resp, err := b.client.Do(req)
	if err != nil {
		return "", errors.New("无法连接当前推理服务或已超时；未切换服务")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("当前推理服务返回 HTTP %d；未切换服务", resp.StatusCode)
	}
	raw, err := io.ReadAll(io.LimitReader(resp.Body, maxResponse+1))
	if err != nil || len(raw) > maxResponse {
		return "", errors.New("推理响应不可读或过大")
	}
	var out struct {
		Choices []struct {
			Message struct {
				Text string `json:"content"`
			} `json:"message"`
			Finish json.RawMessage `json:"finish_reason"`
		} `json:"choices"`
	}
	if json.Unmarshal(raw, &out) != nil || len(out.Choices) == 0 || !utf8.Valid(raw) {
		return "", errors.New("推理服务未返回可读文本")
	}
	choice := out.Choices[0]
	// The pinned local engine marks exhausted generation as "length" even
	// when it returns nonempty text. Do not present it as completed. Keep
	// online and missing/unknown finish metadata backward compatible.
	if rejectTruncated {
		var finish string
		if json.Unmarshal(choice.Finish, &finish) == nil && finish == "length" {
			return "", errStreamLength
		}
	}
	if strings.TrimSpace(choice.Message.Text) == "" {
		return "", errors.New("推理服务未返回可读文本")
	}
	return choice.Message.Text, nil
}

type app struct {
	host, origin, mode, csrf, cookieName, session string
	backend                                       backend
	slots                                         chan struct{}
	streamPreview                                 bool
	streamTiming                                  streamTiming
}

func newApp(host, mode string, b backend) (*app, error) {
	ip, port, err := net.SplitHostPort(host)
	if err != nil || ip != "127.0.0.1" || port == "" {
		return nil, errors.New("界面只允许固定 IPv4 回环地址")
	}
	csrf, e1 := token(32)
	sess, e2 := token(32)
	suffix, e3 := token(8)
	if e1 != nil || e2 != nil || e3 != nil {
		return nil, errors.New("无法建立安全本地会话")
	}
	return &app{host: host, origin: "http://" + host, mode: mode, csrf: csrf,
		cookieName: "voidsession_" + suffix, session: sess, backend: b, slots: make(chan struct{}, 1)}, nil
}

func (a *app) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	h := w.Header()
	h.Set("Cache-Control", "no-store")
	h.Set("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
	h.Set("Referrer-Policy", "no-referrer")
	h.Set("X-Content-Type-Options", "nosniff")
	h.Set("X-Frame-Options", "DENY")
	h.Set("Cross-Origin-Resource-Policy", "same-origin")
	h.Set("Permissions-Policy", "camera=(), microphone=(), geolocation=(), display-capture=()")
	ip, _, err := net.SplitHostPort(r.RemoteAddr)
	if r.Host != a.host || err != nil || ip != "127.0.0.1" || r.URL.IsAbs() {
		http.Error(w, "仅允许回环地址", http.StatusForbidden)
		return
	}
	switch {
	case r.Method == http.MethodGet && r.URL.Path == "/":
		http.SetCookie(w, &http.Cookie{Name: a.cookieName, Value: a.session,
			Path: "/", HttpOnly: true, SameSite: http.SameSiteStrictMode})
		h.Set("Content-Type", "text/html; charset=utf-8")
		u, _ := url.Parse(a.backend.endpoint)
		view := struct {
			CSRF, Mode, Provider string
			StreamPreview        bool
		}{a.csrf, a.mode, u.Host, a.mode == "offline" && a.streamPreview}
		_ = index.ExecuteTemplate(w, "index.html", view)
	case r.Method == http.MethodGet && r.URL.Path == "/app.js":
		h.Set("Content-Type", "text/javascript; charset=utf-8")
		b, _ := files.ReadFile("web/app.js")
		_, _ = w.Write(b)
	case r.Method == http.MethodGet && r.URL.Path == "/evidence.js":
		h.Set("Content-Type", "text/javascript; charset=utf-8")
		b, _ := files.ReadFile("web/evidence.js")
		_, _ = w.Write(b)
	case r.Method == http.MethodGet && r.URL.Path == "/style.css":
		h.Set("Content-Type", "text/css; charset=utf-8")
		b, _ := files.ReadFile("web/style.css")
		_, _ = w.Write(b)
	case r.Method == http.MethodPost && r.URL.Path == "/api/chat":
		a.chat(w, r)
	case a.mode == "offline" && a.streamPreview && r.Method == http.MethodPost && r.URL.Path == "/api/chat/stream":
		a.chatStream(w, r)
	default:
		http.NotFound(w, r)
	}
}

func writeJSON(w http.ResponseWriter, status int, key, value string) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]string{key: value})
}

func same(a, b string) bool {
	return subtle.ConstantTimeCompare([]byte(a), []byte(b)) == 1
}

func validMessages(msgs []message) bool {
	if len(msgs) == 0 || len(msgs) > maxTurns || len(msgs)%2 == 0 {
		return false
	}
	total := 0
	for i, m := range msgs {
		role := "user"
		if i%2 != 0 {
			role = "assistant"
		}
		total += len(m.Text)
		if m.Role != role || len(m.Text) > maxTurn || strings.TrimSpace(m.Text) == "" || !utf8.ValidString(m.Text) {
			return false
		}
	}
	return total <= maxTotal
}

func (a *app) readChat(w http.ResponseWriter, r *http.Request) ([]message, bool) {
	fail := func(status int, text string) { writeJSON(w, status, "error", text) }
	cookies := r.CookiesNamed(a.cookieName)
	tokens := r.Header.Values("X-Void-CSRF")
	if origins := r.Header.Values("Origin"); len(origins) != 1 || origins[0] != a.origin ||
		len(cookies) != 1 || !same(cookies[0].Value, a.session) || len(tokens) != 1 || !same(tokens[0], a.csrf) {
		fail(http.StatusForbidden, "本机会话无效；请从程序提供的地址重新打开")
		return nil, false
	}
	kind, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if err != nil || kind != "application/json" {
		fail(http.StatusUnsupportedMediaType, "仅接受 JSON")
		return nil, false
	}
	defer r.Body.Close()
	payload, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxRequest))
	if err != nil {
		var max *http.MaxBytesError
		if errors.As(err, &max) {
			fail(http.StatusRequestEntityTooLarge, "对话请求过大")
		} else {
			fail(http.StatusBadRequest, "请求不完整")
		}
		return nil, false
	}
	if !utf8.Valid(payload) {
		fail(http.StatusBadRequest, "请求必须是 UTF-8")
		return nil, false
	}
	var input struct {
		Messages []message `json:"messages"`
		OnlineOK bool      `json:"online_ok"`
	}
	d := json.NewDecoder(bytes.NewReader(payload))
	d.DisallowUnknownFields()
	if d.Decode(&input) != nil || d.Decode(new(any)) != io.EOF || !validMessages(input.Messages) {
		fail(http.StatusBadRequest, "对话为空、太长或格式不正确")
		return nil, false
	}
	if a.mode == "online" && !input.OnlineOK {
		fail(http.StatusForbidden, "每次发送到在线服务前都需要确认")
		return nil, false
	}
	if a.mode == "offline" && input.OnlineOK {
		fail(http.StatusBadRequest, "当前为离线模式")
		return nil, false
	}
	return input.Messages, true
}

func (a *app) chat(w http.ResponseWriter, r *http.Request) {
	messages, ok := a.readChat(w, r)
	if !ok {
		return
	}
	fail := func(status int, text string) { writeJSON(w, status, "error", text) }
	select {
	case a.slots <- struct{}{}:
		defer func() { <-a.slots }()
	default:
		fail(http.StatusTooManyRequests, "上一条还在生成，请稍候")
		return
	}
	reply, err := a.backend.answer(r.Context(), messages, a.mode == "offline")
	if err != nil {
		fail(http.StatusBadGateway, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, "reply", reply)
}
