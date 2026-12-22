package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"mime"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

const (
	maxSSEBytes   = 1 << 20
	maxSSEEvent   = 16 << 10
	maxChatDeltas = 2048
	maxStreamText = 64 << 10
)

var (
	errBadStream      = errors.New("本机引擎未返回完整的文本流；可改用普通回复")
	errStreamIdle     = errors.New("本机模型长时间未输出，已停止")
	errStreamDeadline = errors.New("本机流式回复超时，已停止")
	errStreamLength   = errors.New("本次回复达到生成上限，未加入对话；请拆分问题")
	errDownstream     = errors.New("浏览器已停止接收")
)

type streamTiming struct {
	operation, first, idle time.Duration
}

func (t streamTiming) withDefaults() streamTiming {
	if t.operation <= 0 {
		t.operation = 118 * time.Second
	}
	if t.first <= 0 {
		t.first = 76 * time.Second
	}
	if t.idle <= 0 {
		t.idle = 26 * time.Second
	}
	return t
}

// Only valid, nonempty text extends the idle limit. Keepalives, headers,
// partial bytes, reasoning and unknown frames do not count as progress.
func streamWatch(parent context.Context, t streamTiming) (context.Context, func() bool, func()) {
	total, stopTotal := context.WithTimeoutCause(parent, t.operation, errStreamDeadline)
	ctx, cancel := context.WithCancelCause(total)
	update := make(chan struct{})
	go func() {
		deadline := time.NewTimer(t.first)
		defer deadline.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-deadline.C:
				cancel(errStreamIdle)
				return
			case <-update:
				deadline.Reset(t.idle)
			}
		}
	}()
	mark := func() bool {
		select {
		case <-ctx.Done():
			return false
		case update <- struct{}{}:
			return true
		}
	}
	stop := func() { cancel(context.Canceled); stopTotal() }
	return ctx, mark, stop
}

func localStreamEndpoint(endpoint string) bool {
	u, err := url.Parse(endpoint)
	if err != nil || u.Scheme != "http" || u.Hostname() != "127.0.0.1" ||
		u.Path != "/v1/chat/completions" || u.RawQuery != "" || u.ForceQuery ||
		u.User != nil || u.Opaque != "" || u.RawPath != "" || strings.Contains(endpoint, "#") {
		return false
	}
	port, err := strconv.Atoi(u.Port())
	return err == nil && port > 0 && port <= 65535 && u.Host == "127.0.0.1:"+strconv.Itoa(port)
}

func (b backend) stream(ctx context.Context, msgs []message, progress func() bool, emit func(string) error) error {
	if !localStreamEndpoint(b.endpoint) || b.client == nil {
		return errBadStream
	}
	body, err := json.Marshal(struct {
		Model     string    `json:"model"`
		Messages  []message `json:"messages"`
		Stream    bool      `json:"stream"`
		MaxTokens int       `json:"max_tokens"`
	}{b.model, msgs, true, 512})
	if err != nil {
		return errBadStream
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, b.endpoint, bytes.NewReader(body))
	if err != nil {
		return errBadStream
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept", "text/event-stream")
	req.Header.Set("Accept-Encoding", "identity")
	req.Header.Set("Authorization", "Bearer "+b.key)
	// Defense in depth: streaming requests must never follow a redirect.
	client := *b.client
	client.CheckRedirect = func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }
	resp, err := client.Do(req)
	if err != nil {
		if ctx.Err() != nil {
			return context.Cause(ctx)
		}
		return errors.New("无法连接本机推理引擎；没有重试或切换服务")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("本机推理引擎返回 HTTP %d；没有重试或切换服务", resp.StatusCode)
	}
	kind, _, err := mime.ParseMediaType(resp.Header.Get("Content-Type"))
	if err != nil || kind != "text/event-stream" || (resp.ContentLength > maxSSEBytes) ||
		(resp.Header.Get("Content-Encoding") != "" && !strings.EqualFold(resp.Header.Get("Content-Encoding"), "identity")) {
		return errBadStream
	}
	err = parseChatSSE(resp.Body, func(s string) error {
		if strings.TrimSpace(s) != "" && !progress() {
			return context.Cause(ctx)
		}
		return emit(s)
	})
	if ctx.Err() != nil {
		return context.Cause(ctx)
	}
	return err
}

type localChunk struct {
	Object  string `json:"object"`
	Choices []struct {
		Index        *int            `json:"index"`
		Delta        json.RawMessage `json:"delta"`
		Finish       *string         `json:"finish_reason"`
		ToolCalls    json.RawMessage `json:"tool_calls"`
		FunctionCall json.RawMessage `json:"function_call"`
	} `json:"choices"`
}

type localDelta struct {
	Role    *string `json:"role"`
	Content *string `json:"content"`
}

// encoding/json replaces lone escaped surrogates with U+FFFD. Reject
// malformed scalar sequences explicitly while keeping literal U+FFFD valid.
func validScalarEscapes(src []byte) bool {
	for i := 0; i < len(src); i++ {
		if src[i] != '\\' {
			continue
		}
		i++
		if i >= len(src) {
			return false
		}
		if src[i] != 'u' {
			continue
		}
		if i+4 >= len(src) {
			return false
		}
		code, err := strconv.ParseUint(string(src[i+1:i+5]), 16, 16)
		if err != nil {
			return false
		}
		i += 4
		if code >= 0xDC00 && code <= 0xDFFF {
			return false
		}
		if code >= 0xD800 && code <= 0xDBFF {
			if i+6 >= len(src) || src[i+1] != '\\' || src[i+2] != 'u' {
				return false
			}
			next, err := strconv.ParseUint(string(src[i+3:i+7]), 16, 16)
			if err != nil || next < 0xDC00 || next > 0xDFFF {
				return false
			}
			i += 6
		}
	}
	return true
}

func parseChatSSE(src io.Reader, emit func(string) error) error {
	lr := &io.LimitedReader{R: src, N: maxSSEBytes + 1}
	scan := bufio.NewScanner(lr)
	scan.Buffer(make([]byte, 4096), maxSSEEvent)
	var payload bytes.Buffer
	events, used := 0, 0
	stopped, hasText := false, false
	for scan.Scan() {
		line := scan.Bytes()
		if lr.N <= 0 || !utf8.Valid(line) {
			return errBadStream
		}
		switch {
		case len(line) == 0:
			if payload.Len() == 0 {
				continue
			}
			record := payload.Bytes()
			events++
			if events > maxChatDeltas {
				return errBadStream
			}
			if bytes.Equal(record, []byte("[DONE]")) {
				if stopped && hasText {
					return nil
				}
				return errBadStream
			}
			if stopped {
				return errBadStream
			}
			var chunk localChunk
			if json.Unmarshal(record, &chunk) != nil || chunk.Object != "chat.completion.chunk" || len(chunk.Choices) != 1 {
				return errBadStream
			}
			c := chunk.Choices[0]
			if c.Index == nil || *c.Index != 0 || len(c.ToolCalls) != 0 || len(c.FunctionCall) != 0 ||
				len(c.Delta) == 0 || c.Delta[0] != '{' {
				return errBadStream
			}
			var d localDelta
			dec := json.NewDecoder(bytes.NewReader(c.Delta))
			dec.DisallowUnknownFields()
			if dec.Decode(&d) != nil || !validScalarEscapes(c.Delta) || (d.Role != nil && *d.Role != "assistant") {
				return errBadStream
			}
			if c.Finish != nil {
				if *c.Finish == "length" {
					return errStreamLength
				}
				if *c.Finish != "stop" || (d.Content != nil && *d.Content != "") {
					return errBadStream
				}
				stopped = true
			} else if d.Content != nil && *d.Content != "" {
				delta := *d.Content
				used += len(delta)
				if used > maxStreamText {
					return errBadStream
				}
				hasText = hasText || strings.TrimSpace(delta) != ""
				if err := emit(delta); err != nil {
					return err
				}
			}
			payload.Reset()
		case bytes.HasPrefix(line, []byte(":")):
			// No timeout refresh for heartbeat comments.
		case bytes.HasPrefix(line, []byte("data:")):
			data := bytes.TrimPrefix(line, []byte("data:"))
			data = bytes.TrimPrefix(data, []byte(" "))
			if payload.Len()+1+len(data) > maxSSEEvent {
				return errBadStream
			}
			if payload.Len() > 0 {
				payload.WriteByte('\n')
			}
			payload.Write(data)
		default:
			return errBadStream
		}
	}
	// Even a clean transport EOF is not a successful turn before [DONE].
	return errBadStream
}

type browserFrame struct {
	Type    string `json:"type"`
	Text    string `json:"text,omitempty"`
	Message string `json:"message,omitempty"`
}

func (a *app) chatStream(w http.ResponseWriter, r *http.Request) {
	msgs, ok := a.readChat(w, r)
	if !ok {
		return
	}
	select {
	case a.slots <- struct{}{}:
		defer func() { <-a.slots }()
	default:
		writeJSON(w, http.StatusTooManyRequests, "error", "上一条还在生成，请稍候")
		return
	}
	ctx, progress, stop := streamWatch(r.Context(), a.streamTiming.withDefaults())
	defer stop()
	rc := http.NewResponseController(w)
	enc := json.NewEncoder(w)
	started := false
	write := func(frame browserFrame) error {
		if r.Context().Err() != nil {
			return errDownstream
		}
		// Bound each network write even when the client stops reading, and
		// clear this socket deadline while waiting for the next engine token.
		if err := rc.SetWriteDeadline(time.Now().Add(4 * time.Second)); err != nil && !errors.Is(err, http.ErrNotSupported) {
			return errDownstream
		}
		if !started {
			w.Header().Set("Content-Type", "application/x-ndjson; charset=utf-8")
			started = true
		}
		if enc.Encode(frame) != nil || rc.Flush() != nil {
			return errDownstream
		}
		_ = rc.SetWriteDeadline(time.Time{})
		return nil
	}
	err := a.backend.stream(ctx, msgs, progress, func(s string) error {
		return write(browserFrame{Type: "delta", Text: s})
	})
	if r.Context().Err() != nil || errors.Is(err, errDownstream) {
		return
	}
	if err != nil {
		if started {
			_ = write(browserFrame{Type: "error", Message: err.Error()})
		} else {
			status := http.StatusBadGateway
			if errors.Is(err, errStreamIdle) || errors.Is(err, errStreamDeadline) {
				status = http.StatusGatewayTimeout
			}
			writeJSON(w, status, "error", err.Error())
		}
		return
	}
	_ = write(browserFrame{Type: "done"})
}
