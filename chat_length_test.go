package main

import (
	"encoding/json"
	"io"
	"net/http"
	"strings"
	"sync/atomic"
	"testing"
)

func TestOrdinaryCompletionLengthByMode(t *testing.T) {
	const partial = "合成的未完成内容"
	tests := []struct {
		name, mode, choiceFields, text string
		status                         int
	}{
		{"offline explicit limit", "offline", `"finish_reason":"length",`, partial, 502},
		{"offline escaped explicit limit", "offline", `"finish_reason":"\u006cength",`, partial, 502},
		{"offline limit without visible text", "offline", `"finish_reason":"length",`, "", 502},
		{"offline completed", "offline", `"finish_reason":"stop",`, "已完成", 200},
		{"offline absent metadata", "offline", "", "兼容旧格式", 200},
		{"offline null metadata", "offline", `"finish_reason":null,`, "兼容空字段", 200},
		{"online explicit limit unchanged", "online", `"finish_reason":"length",`, partial, 200},
		{"online unknown metadata unchanged", "online", `"finish_reason":{"provider":"other"},`, "兼容旧格式", 200},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			var requests atomic.Int32
			s := stub(t, func(w http.ResponseWriter, r *http.Request) {
				requests.Add(1)
				var intent struct {
					Stream    bool `json:"stream"`
					MaxTokens int  `json:"max_tokens"`
				}
				if r.Method != http.MethodPost || r.URL.Path != "/v1/chat/completions" ||
					json.NewDecoder(r.Body).Decode(&intent) != nil || intent.Stream || intent.MaxTokens != 512 {
					t.Error("not the preserved ordinary engine request")
				}
				content, _ := json.Marshal(tc.text)
				io.WriteString(w, `{"choices":[{`+tc.choiceFields+`"message":{"content":`+string(content)+`}}]}`)
			})
			c := newClient()
			t.Cleanup(c.CloseIdleConnections)
			a := testApp(t, tc.mode, backend{s.URL + "/v1/chat/completions", "synthetic-key", "synthetic-model", c})
			body := `{"messages":[{"role":"user","content":"请整理这段演示文字"}],"online_ok":false}`
			if tc.mode == "online" {
				if denied := post(t, a, body, nil); denied.Code != 403 || requests.Load() != 0 {
					t.Fatalf("online consent lost: %d, requests=%d", denied.Code, requests.Load())
				}
				body = strings.Replace(body, "false", "true", 1)
			}
			w := post(t, a, body, nil)
			if w.Code != tc.status || requests.Load() != 1 {
				t.Fatalf("result %d, requests=%d, body %s", w.Code, requests.Load(), w.Body.String())
			}
			var reply map[string]string
			if err := json.Unmarshal(w.Body.Bytes(), &reply); err != nil || len(reply) != 1 {
				t.Fatalf("response must keep its JSON shape: %v %q", err, w.Body.String())
			}
			if tc.status == 502 {
				if reply["error"] != errStreamLength.Error() || strings.Contains(w.Body.String(), partial) {
					t.Fatalf("truncated text should not be returned: %v", reply)
				}
			} else if reply["reply"] != tc.text {
				t.Fatalf("changed successful reply: %v", reply)
			}
		})
	}
}
