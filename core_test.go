package main

import (
	"context"
	"crypto/tls"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
)

func stub(t *testing.T, f http.HandlerFunc) *httptest.Server {
	t.Helper()
	s := httptest.NewServer(f)
	t.Cleanup(s.Close)
	return s
}

func testApp(t *testing.T, mode string, b backend) *app {
	t.Helper()
	a, err := newApp("127.0.0.1:39991", mode, b)
	if err != nil {
		t.Fatal(err)
	}
	return a
}

func post(t *testing.T, a *app, body string, alter func(*http.Request)) *httptest.ResponseRecorder {
	t.Helper()
	r := httptest.NewRequest(http.MethodPost, "/api/chat", strings.NewReader(body))
	r.Host, r.RemoteAddr = a.host, "127.0.0.1:39990"
	r.Header.Set("Origin", a.origin)
	r.Header.Set("Content-Type", "application/json")
	r.Header.Set("X-Void-CSRF", a.csrf)
	r.AddCookie(&http.Cookie{Name: a.cookieName, Value: a.session})
	if alter != nil {
		alter(r)
	}
	w := httptest.NewRecorder()
	a.ServeHTTP(w, r)
	return w
}

func TestLocalSessionGuards(t *testing.T) {
	seen := atomic.Int32{}
	s := stub(t, func(w http.ResponseWriter, r *http.Request) {
		seen.Add(1)
		if r.URL.Path != "/v1/chat/completions" || r.Header.Get("Authorization") != "Bearer test-key" {
			t.Error("unexpected backend request")
		}
		var b map[string]json.RawMessage
		if err := json.NewDecoder(r.Body).Decode(&b); err != nil {
			t.Error(err)
		}
		if string(b["model"]) != `"void-local"` || string(b["stream"]) != "false" || b["tools"] != nil {
			t.Error("unexpected backend payload")
		}
		io.WriteString(w, `{"choices":[{"message":{"content":"你好，离线测试。"}}]}`)
	})
	c := newClient()
	t.Cleanup(c.CloseIdleConnections)
	a := testApp(t, "offline", backend{s.URL + "/v1/chat/completions", "test-key", "void-local", c})
	b := testApp(t, "offline", a.backend)
	if a.csrf == b.csrf || a.session == b.session || a.cookieName == b.cookieName {
		t.Fatal("session tokens reused")
	}
	body := `{"messages":[{"role":"user","content":"你好"}],"online_ok":false}`
	cases := []struct {
		name, request string
		alter         func(*http.Request)
		code          int
	}{
		{"different host", body, func(r *http.Request) { r.Host = "evil.invalid:39991" }, 403},
		{"different peer", body, func(r *http.Request) { r.RemoteAddr = "192.0.2.9:39990" }, 403},
		{"missing origin", body, func(r *http.Request) { r.Header.Del("Origin") }, 403},
		{"two origins", body, func(r *http.Request) { r.Header.Add("Origin", a.origin) }, 403},
		{"wrong origin port", body, func(r *http.Request) { r.Header.Set("Origin", "http://127.0.0.1:39989") }, 403},
		{"missing cookie", body, func(r *http.Request) { r.Header.Del("Cookie") }, 403},
		{"wrong csrf", body, func(r *http.Request) { r.Header.Set("X-Void-CSRF", b.csrf) }, 403},
		{"plain body", body, func(r *http.Request) { r.Header.Set("Content-Type", "text/plain") }, 415},
		{"large body", strings.Repeat(" ", maxRequest+1), nil, 413},
		{"invalid UTF8", body + "\xff", nil, 400},
		{"trailing object", body + "{}", nil, 400},
		{"out of scope options", `{"messages":[{"role":"user","content":"x"}],"tools":[{}]}`, nil, 400},
		{"misordered roles", `{"messages":[{"role":"assistant","content":"x"}]}`, nil, 400},
		{"online forbidden in offline", strings.Replace(body, "false", "true", 1), nil, 400},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			w := post(t, a, tc.request, tc.alter)
			if w.Code != tc.code {
				t.Errorf("got %d, want %d: %s", w.Code, tc.code, w.Body.String())
			}
			if w.Header().Get("Access-Control-Allow-Origin") != "" {
				t.Fatal("emits CORS header")
			}
		})
	}
	if seen.Load() != 0 {
		t.Fatal("invalid input contacted backend")
	}
	w := post(t, a, body, nil)
	if w.Code != 200 || !strings.Contains(w.Body.String(), "你好，离线测试。") || seen.Load() != 1 {
		t.Fatalf("valid request: %d %s", w.Code, w.Body.String())
	}
}

func TestIndexAndNoFiles(t *testing.T) {
	a := testApp(t, "online", backend{endpoint: "https://example.invalid/v1/chat/completions", key: "NEVER_SHOW", model: "NEVER_SHOW"})
	req := func(path string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(http.MethodGet, path, nil)
		r.Host, r.RemoteAddr = a.host, "127.0.0.1:39992"
		w := httptest.NewRecorder()
		a.ServeHTTP(w, r)
		return w
	}
	w := req("/")
	if w.Code != 200 {
		t.Fatal(w.Code)
	}
	h := w.Header()
	if !strings.Contains(h.Get("Set-Cookie"), "HttpOnly; SameSite=Strict") ||
		!strings.Contains(h.Get("Content-Security-Policy"), "frame-ancestors 'none'") ||
		h.Get("Cache-Control") != "no-store" || h.Get("Permissions-Policy") == "" {
		t.Fatal(h)
	}
	if !strings.Contains(w.Body.String(), a.csrf) || !strings.Contains(w.Body.String(), "在线模式") ||
		!strings.Contains(w.Body.String(), "example.invalid") || strings.Contains(w.Body.String(), "NEVER_SHOW") {
		t.Fatal("incorrect page disclosures")
	}
	if req("/go.mod").Code != 404 || req("/models/model.gguf").Code != 404 {
		t.Fatal("files unexpectedly exposed")
	}
	js := req("/app.js")
	if js.Code != 200 || !strings.Contains(js.Body.String(), "text.textContent = content") ||
		strings.Contains(js.Body.String(), "innerHTML") {
		t.Fatal("client must display model text as text")
	}
}

func TestExplicitTLSAndNoRedirect(t *testing.T) {
	var escaped atomic.Int32
	other := stub(t, func(http.ResponseWriter, *http.Request) { escaped.Add(1) })
	var seen atomic.Int32
	s := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen.Add(1)
		if r.Header.Get("Authorization") != "Bearer test-only" {
			t.Error("wrong authorization")
		}
		http.Redirect(w, r, other.URL, http.StatusTemporaryRedirect)
	}))
	defer s.Close()
	c := newClient()
	defer c.CloseIdleConnections()
	tr := c.Transport.(*http.Transport)
	if tr.Proxy != nil || tr.TLSClientConfig.MinVersion < tls.VersionTLS12 || tr.TLSClientConfig.InsecureSkipVerify {
		t.Fatal("weak TLS or implicit proxy")
	}
	tr.TLSClientConfig.RootCAs = s.Client().Transport.(*http.Transport).TLSClientConfig.RootCAs
	for _, u := range []string{"http://example.invalid/chat/completions", "https://user:pass@example.invalid/chat/completions",
		"https://example.invalid/chat/completions?k=x", "https://example.invalid/chat/completions#x", "https://example.invalid/v1"} {
		if _, err := onlineBackend(u, "m", "test-only", c); err == nil {
			t.Fatalf("accepted %q", u)
		}
	}
	b, err := onlineBackend(s.URL+"/v1/chat/completions", "m", "test-only", c)
	if err != nil {
		t.Fatal(err)
	}
	a := testApp(t, "online", b)
	body := `{"messages":[{"role":"user","content":"mock"}],"online_ok":false}`
	if w := post(t, a, body, nil); w.Code != 403 || seen.Load() != 0 {
		t.Fatal("sent without explicit consent")
	}
	if w := post(t, a, strings.Replace(body, "false", "true", 1), nil); w.Code != 502 || !strings.Contains(w.Body.String(), "307") || seen.Load() != 1 ||
		escaped.Load() != 0 || strings.Contains(w.Body.String(), "test-only") {
		t.Fatalf("redirect handling: %d %s", w.Code, w.Body.String())
	}
}

func TestLocalReadiness(t *testing.T) {
	var locked atomic.Bool
	locked.Store(true)
	s := stub(t, func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/health":
			w.WriteHeader(200)
		case "/v1/models":
			if r.Header.Get("Authorization") != "Bearer probe" {
				t.Error("missing local token")
			}
			w.WriteHeader(200)
		case "/v1/chat/completions":
			if r.Method != http.MethodPost {
				t.Error("must probe actual protected endpoint")
			}
			if locked.Load() {
				w.WriteHeader(401)
			} else {
				w.WriteHeader(400)
			}
		default:
			w.WriteHeader(404)
		}
	})
	c := newClient()
	defer c.CloseIdleConnections()
	if !engineReady(context.Background(), c, s.URL, "probe") {
		t.Fatal("protected backend not accepted")
	}
	locked.Store(false)
	if engineReady(context.Background(), c, s.URL, "probe") {
		t.Fatal("unprotected backend accepted")
	}
}

func TestPortablePathsAndGGUF(t *testing.T) {
	d := t.TempDir()
	p, err := portablePath(d, filepath.Join("models", "local.gguf"))
	if err != nil || p != filepath.Join(d, "models", "local.gguf") {
		t.Fatal(p, err)
	}
	if _, err = portablePath(d, filepath.Join("..", "outside.gguf")); err == nil {
		t.Fatal("path escapes portable root")
	}
	if validGGUF(p) {
		t.Fatal("nonexistent model accepted")
	}
	if err = os.MkdirAll(filepath.Dir(p), 0700); err != nil {
		t.Fatal(err)
	}
	for _, found := range []string{"bad!", "GGUF"} {
		if err = os.WriteFile(p, []byte(found), 0600); err != nil {
			t.Fatal(err)
		}
		if validGGUF(p) != (found == "GGUF") {
			t.Fatal("incorrect GGUF header handling")
		}
	}
	t.Setenv("LLAMA_ARG_HF_REPO", "not-inherited")
	t.Setenv("VOID_API_KEY", "not-inherited")
	t.Setenv("HTTPS_PROXY", "not-inherited")
	if strings.Contains(strings.Join(childEnv(), "\n"), "not-inherited") {
		t.Fatal("child inherits online settings")
	}
}
