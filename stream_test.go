package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"testing/iotest"
	"time"
)

const (
	roleChunk = "data: {\"object\":\"chat.completion.chunk\",\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":null},\"finish_reason\":null}]}\n\n"
	stopChunk = "data: {\"object\":\"chat.completion.chunk\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n"
	doneChunk = "data: [DONE]\n\n"
)

func fakeDelta(value string) string {
	return "data: {\"object\":\"chat.completion.chunk\",\"choices\":[{\"index\":0,\"delta\":{\"content\":" + value + "},\"finish_reason\":null}]}\n\n"
}

func TestSSETextAndTerminator(t *testing.T) {
	// Match the pinned engine wire contract, including TCP fragmentation of
	// individual Hanzi, emoji, CRLF, and a split JSON event.
	x := fakeDelta(`"群星 🪐 �"`)
	x = strings.Replace(x, `"choices":`, "\ndata: \"choices\":", 1)
	raw := strings.ReplaceAll(": idle comment\n"+roleChunk+x+fakeDelta(`"\ud83e\ude90\n<'text'>&"`)+stopChunk+doneChunk, "\n", "\r\n")
	var collected strings.Builder
	err := parseChatSSE(iotest.OneByteReader(strings.NewReader(raw)), func(s string) error {
		collected.WriteString(s)
		return nil
	})
	if err != nil || collected.String() != "群星 🪐 �🪐\n<'text'>&" {
		t.Fatalf("unexpected fragmented SSE: %q, %v", collected.String(), err)
	}
}

func TestSSERejectsInvalidOrIncomplete(t *testing.T) {
	text := fakeDelta(`"好"`)
	for _, tc := range []struct {
		name, payload string
		want          error
	}{
		{"EOF after content", text, errBadStream},
		{"EOF after stop", text + stopChunk, errBadStream},
		{"DONE without finish", text + doneChunk, errBadStream},
		{"unframed DONE", text + stopChunk + "data: [DONE]\n", errBadStream},
		{"empty content", fakeDelta(`"   "`) + stopChunk + doneChunk, errBadStream},
		{"unsupported event", "event: message\n" + text + stopChunk + doneChunk, errBadStream},
		{"content follows finish", text + stopChunk + text + doneChunk, errBadStream},
		{"model length", text + strings.Replace(stopChunk, `"stop"`, `"length"`, 1) + doneChunk, errStreamLength},
		{"bad Unicode byte", fakeDelta("\"\xff\"") + stopChunk + doneChunk, errBadStream},
		{"lone escaped high", fakeDelta(`"\ud83e"`) + stopChunk + doneChunk, errBadStream},
		{"lone escaped low", fakeDelta(`"\ude90"`) + stopChunk + doneChunk, errBadStream},
		{"non-text delta", fakeDelta("true") + stopChunk + doneChunk, errBadStream},
		{"tool call", strings.Replace(text, `"content":"好"`, `"tool_calls":[]`, 1) + stopChunk + doneChunk, errBadStream},
		{"reasoning", strings.Replace(text, `"content":"好"`, `"reasoning_content":"hidden"`, 1) + stopChunk + doneChunk, errBadStream},
		{"choice index", strings.Replace(text, `"index":0`, `"index":1`, 1) + stopChunk + doneChunk, errBadStream},
		{"long line", fakeDelta(`"`+strings.Repeat("z", maxSSEEvent)+`"`) + stopChunk + doneChunk, errBadStream},
		{"oversized total", strings.Repeat(":"+strings.Repeat("z", 1023)+"\n", 1026) + text + stopChunk + doneChunk, errBadStream},
		{"too many deltas", strings.Repeat(fakeDelta(`"x"`), maxChatDeltas) + stopChunk + doneChunk, errBadStream},
		{"too much text", strings.Repeat(fakeDelta(`"`+strings.Repeat("x", 4096)+`"`), 17) + stopChunk + doneChunk, errBadStream},
	} {
		t.Run(tc.name, func(t *testing.T) {
			e := parseChatSSE(strings.NewReader(tc.payload), func(string) error { return nil })
			if !errors.Is(e, tc.want) {
				t.Fatalf("got %v, want %v", e, tc.want)
			}
		})
	}
	got := ""
	if err := parseChatSSE(strings.NewReader(fakeDelta(`"\\ud83e"`)+stopChunk+doneChunk), func(s string) error { got = s; return nil }); err != nil || got != `\ud83e` {
		t.Fatalf("literal escaped backslash changed: %q, %v", got, err)
	}
}

func TestStreamGatesAndLocalOnly(t *testing.T) {
	seen := atomic.Int32{}
	s := stub(t, func(w http.ResponseWriter, r *http.Request) {
		seen.Add(1)
		if r.Header.Get("Authorization") != "Bearer local-secret" || r.Header.Get("Accept") != "text/event-stream" || r.Method != "POST" ||
			r.URL.Path != "/v1/chat/completions" {
			t.Error("wrong local request")
		}
		var obj map[string]json.RawMessage
		if json.NewDecoder(r.Body).Decode(&obj) != nil || len(obj) != 4 || string(obj["stream"]) != "true" || obj["tools"] != nil || string(obj["max_tokens"]) != "512" {
			t.Error("unexpected upstream payload")
		}
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, roleChunk, fakeDelta(`"星<img src='https://never.invalid/'>"`), stopChunk, doneChunk)
	})
	client := newClient()
	t.Cleanup(client.CloseIdleConnections)
	a := testApp(t, "offline", backend{s.URL + "/v1/chat/completions", "local-secret", "void-local", client})
	const request = `{"messages":[{"role":"user","content":"本机文字"}],"online_ok":false}`
	send := func(body string, alter func(*http.Request)) *httptest.ResponseRecorder {
		return post(t, a, body, func(r *http.Request) {
			r.URL.Path = "/api/chat/stream"
			if alter != nil {
				alter(r)
			}
		})
	}
	if w := send(request, nil); w.Code != 404 {
		t.Fatal("ordinary build exposed stream", w.Code)
	}
	a.streamPreview = true
	a.mode = "online"
	if w := send(request, nil); w.Code != 404 {
		t.Fatal("online exposed stream", w.Code)
	}
	a.mode = "offline"
	for _, tc := range []struct {
		name, body string
		alter      func(*http.Request)
		want       int
	}{
		{"wrong origin", request, func(r *http.Request) { r.Header.Set("Origin", "http://127.0.0.1:9") }, 403},
		{"no cookie", request, func(r *http.Request) { r.Header.Del("Cookie") }, 403},
		{"duplicate cookie", request, func(r *http.Request) { r.AddCookie(&http.Cookie{Name: a.cookieName, Value: a.session}) }, 403},
		{"no csrf", request, func(r *http.Request) { r.Header.Del("X-Void-CSRF") }, 403},
		{"duplicate csrf", request, func(r *http.Request) { r.Header.Add("X-Void-CSRF", a.csrf) }, 403},
		{"sends tools", strings.TrimSuffix(request, "}") + `,"tools":[{}]}`, nil, 400},
		{"online consent", strings.Replace(request, "false", "true", 1), nil, 400},
		{"oversize request", strings.Repeat(" ", maxRequest+1), nil, 413},
	} {
		t.Run(tc.name, func(t *testing.T) {
			w := send(tc.body, tc.alter)
			if w.Code != tc.want {
				t.Fatalf("got %d: %s", w.Code, w.Body.String())
			}
		})
	}
	if seen.Load() != 0 {
		t.Fatal("invalid request reached loopback backend")
	}
	w := send(request, nil)
	if w.Code != 200 || !strings.HasPrefix(w.Header().Get("Content-Type"), "application/x-ndjson") ||
		w.Header().Get("Cache-Control") != "no-store" || w.Header().Get("Access-Control-Allow-Origin") != "" ||
		seen.Load() != 1 {
		t.Fatalf("bad stream response: %d %s", w.Code, w.Body.String())
	}
	d := json.NewDecoder(w.Body)
	var a1, a2 browserFrame
	if d.Decode(&a1) != nil || d.Decode(&a2) != nil || d.Decode(new(any)) != io.EOF || a1.Type != "delta" || !strings.HasPrefix(a1.Text, "星<img") ||
		a2.Type != "done" || a2.Text != "" {
		t.Fatalf("frames: %+v %+v", a1, a2)
	}
}

func TestStreamRejectsRedirectOrWrongEndpoint(t *testing.T) {
	escaped := atomic.Int32{}
	other := stub(t, func(w http.ResponseWriter, r *http.Request) { escaped.Add(1) })
	redir := stub(t, func(w http.ResponseWriter, r *http.Request) {
		http.Redirect(w, r, other.URL, http.StatusTemporaryRedirect)
	})
	c := newClient()
	t.Cleanup(c.CloseIdleConnections)
	c.CheckRedirect = nil // The independent streaming path must still fail closed.
	b := backend{redir.URL + "/v1/chat/completions", "local-secret", "void-local", c}
	err := b.stream(context.Background(), []message{{"user", "x"}}, func() bool { return true }, func(string) error { return nil })
	if err == nil || !strings.Contains(err.Error(), "307") || escaped.Load() != 0 {
		t.Fatalf("redirect followed? %v", err)
	}
	for _, endpoint := range []string{"http://localhost:123/v1/chat/completions", "http://127.0.0.2:123/v1/chat/completions",
		"https://127.0.0.1:123/v1/chat/completions", "http://127.0.0.1:123/v1/chat/completions?x=1",
		"http://127.0.0.1:123/v1/chat/completions#", "http://127.0.0.1:123/chat/completions"} {
		if localStreamEndpoint(endpoint) {
			t.Fatalf("accepted endpoint %q", endpoint)
		}
	}
}

func TestStreamIdleOperationAndEOF(t *testing.T) {
	for _, tc := range []struct {
		name, raw, msg string
		wait           bool
		timing         streamTiming
	}{
		{"late initial body", ": healthy heartbeat\n\n", "长时间", true, streamTiming{time.Second, 125 * time.Millisecond, time.Second}},
		{"idle after text", fakeDelta(`"正在"`), "长时间", true, streamTiming{time.Second, time.Second, 125 * time.Millisecond}},
		{"total duration", fakeDelta(`"正在"`), "超时", true, streamTiming{125 * time.Millisecond, time.Second, time.Second}},
		{"EOF after text", fakeDelta(`"正在"`), "未返回完整", false, streamTiming{}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			s := stub(t, func(w http.ResponseWriter, r *http.Request) {
				w.Header().Set("Content-Type", "text/event-stream")
				fmt.Fprint(w, tc.raw)
				w.(http.Flusher).Flush()
				if tc.wait {
					select {
					case <-r.Context().Done():
					case <-time.After(2 * time.Second):
						t.Error("upstream still running")
					}
				}
			})
			client := newClient()
			t.Cleanup(client.CloseIdleConnections)
			a := testApp(t, "offline", backend{s.URL + "/v1/chat/completions", "test", "void-local", client})
			a.streamPreview = true
			a.streamTiming = tc.timing
			w := post(t, a, `{"messages":[{"role":"user","content":"问题"}]}`, func(r *http.Request) { r.URL.Path = "/api/chat/stream" })
			if !strings.Contains(w.Body.String(), tc.msg) || strings.Contains(w.Body.String(), `"type":"done"`) {
				t.Fatalf("wrong terminal response: %d %s", w.Code, w.Body.String())
			}
			if tc.name == "late initial body" && w.Code != http.StatusGatewayTimeout {
				t.Fatal(w.Code)
			}
		})
	}
}

func TestStreamDisconnectCancelsUpstream(t *testing.T) {
	canceled := make(chan struct{})
	engine := stub(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, fakeDelta(`"只在预览"`))
		w.(http.Flusher).Flush()
		select {
		case <-r.Context().Done():
			close(canceled)
		case <-time.After(3 * time.Second):
			t.Error("browser disconnect did not propagate")
		}
	})
	c := newClient()
	t.Cleanup(c.CloseIdleConnections)
	srv := httptest.NewUnstartedServer(nil)
	a, err := newApp(srv.Listener.Addr().String(), "offline", backend{engine.URL + "/v1/chat/completions", "key", "void-local", c})
	if err != nil {
		t.Fatal(err)
	}
	a.streamPreview = true
	srv.Config.Handler = a
	srv.Start()
	t.Cleanup(srv.Close)
	ctx, stop := context.WithTimeout(context.Background(), 2*time.Second)
	defer stop()
	r, err := http.NewRequestWithContext(ctx, "POST", srv.URL+"/api/chat/stream", bytes.NewBufferString(`{"messages":[{"role":"user","content":"本机文字"}]}`))
	if err != nil {
		t.Fatal(err)
	}
	r.Header.Set("Origin", a.origin)
	r.Header.Set("Content-Type", "application/json")
	r.Header.Set("X-Void-CSRF", a.csrf)
	r.AddCookie(&http.Cookie{Name: a.cookieName, Value: a.session})
	resp, err := c.Do(r)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	line, err := bufio.NewReader(resp.Body).ReadString('\n')
	if err != nil || !strings.Contains(line, "只在预览") {
		t.Fatalf("no provisional chunk: %q, %v", line, err)
	}
	stop()
	resp.Body.Close()
	select {
	case <-canceled:
	case <-time.After(2 * time.Second):
		t.Fatal("upstream cancellation not observed")
	}
}
