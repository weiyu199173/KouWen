package main

import (
	"bytes"
	"errors"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func fakeInspection(t *testing.T) (root, exe, engine, model string) {
	t.Helper()
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	exe = filepath.Join(root, "private-launcher")
	model, engine = defaultLocalPaths()
	model, engine = filepath.Join(root, model), filepath.Join(root, engine)
	for p, value := range map[string]string{exe: "fake launcher", engine: "fake engine; never executed", model: "GGUFsome data"} {
		if err := os.MkdirAll(filepath.Dir(p), 0o700); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, []byte(value), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	return
}

func TestInspectReportsLayoutWithoutKeysOrPaths(t *testing.T) {
	root, exe, engine, model := fakeInspection(t)
	for _, key := range []string{"", "secret-that-must-not-be-printed"} {
		t.Setenv("VOID_API_KEY", key)
		var out bytes.Buffer
		err := inspectOfflineCLI(&out, []string{"--inspect-offline", "-mode", "offline", "-model", model},
			func() (string, error) { return exe, nil })
		if err != nil {
			t.Fatal(err)
		}
		got := out.String()
		for _, want := range []string{runtime.GOOS + "/" + runtime.GOARCH, "相对启动器的路径", "绝对路径",
			"13 字节", "首 4 字节为 GGUF", "未执行", "未验证模型身份"} {
			if !strings.Contains(got, want) {
				t.Fatalf("missing %q in %q", want, got)
			}
		}
		for _, hidden := range []string{root, model, engine, "private-launcher", "secret-that-must-not-be-printed"} {
			if strings.Contains(got, hidden) {
				t.Fatalf("disclosed %q", hidden)
			}
		}
	}
}

func TestInspectShortWrongAndMissing(t *testing.T) {
	root, exe, engine, model := fakeInspection(t)
	for _, r := range []struct{ bytes, want string }{
		{"", "短于 4 字节"},
		{"GGU", "短于 4 字节"},
		{"INVALID", "不是可读的 GGUF"},
	} {
		if err := os.WriteFile(model, []byte(r.bytes), 0o600); err != nil {
			t.Fatal(err)
		}
		var out bytes.Buffer
		if err := inspectOfflineCLI(&out, []string{"-inspect-offline"},
			func() (string, error) { return exe, nil }); err == nil || !strings.Contains(out.String(), r.want) {
			t.Fatalf("invalid file was accepted or not described: %s, %v", out.String(), err)
		}
	}
	if err := os.Rename(engine, engine+".saved"); err != nil {
		t.Fatal(err)
	}
	got := inspectFile(root, engine, false)
	if got.ok || !strings.Contains(got.detail, "不存在") {
		t.Fatalf("%+v", got)
	}
	other := filepath.Join(root, "synthetic.bin")
	if err := os.WriteFile(other, []byte("GGUF"), 0o600); err != nil {
		t.Fatal(err)
	}
	if r := inspectFile(root, other, true); r.ok || !strings.Contains(r.detail, "后缀") {
		t.Fatalf("%+v", r)
	}
}

func TestInspectionArgumentsNeverFallThrough(t *testing.T) {
	for _, args := range [][]string{
		{"-inspect-offline=false"}, {"--inspect-offline=maybe"},
		{"-mode", "online", "--inspect-offline"},
		{"-inspect-offline", "-endpoint", "https://private.example/secret"},
		{"-inspect-offline", "-remote-model", "private-model"},
		{"-inspect-offline", "-threads", "2"},
		{"-inspect-offline", "-ctx", "2048"},
		{"-stream-preview", "-inspect-offline"},
		{"-inspect-offline", "-expected-model-sha256", strings.Repeat("a", 64)},
		{"-inspect-offline", "/private/extra-positional"},
		{"--", "-inspect-offline"},
	} {
		if !inspectionRequested(args) {
			t.Fatal("failed to identify inspection argument")
		}
		var out bytes.Buffer
		err := inspectOfflineCLI(&out, args, func() (string, error) {
			t.Fatal("invalid flags reached launcher lookup")
			return "", nil
		})
		if err == nil || out.Len() != 0 || strings.Contains(err.Error(), "private") {
			t.Fatalf("invalid input not handled privately: %v %s", err, out.String())
		}
	}
	for _, args := range [][]string{nil, {"-mode", "online"}, {"-model=./-inspect-offline"}} {
		if inspectionRequested(args) {
			t.Fatal("normal invocation captured")
		}
	}
}

func TestInspectRejectsSpecialFilesAndLinks(t *testing.T) {
	root, exe, _, model := fakeInspection(t)
	for _, path := range []string{root, "../outside.gguf", "https://example.invalid/a.gguf",
		"//server/share/model.gguf", `\\.\pipe\ignored`, "file\x00.gguf"} {
		if inspectFile(root, path, true).ok {
			t.Fatalf("unsafe path accepted: %s", path)
		}
	}
	if runtime.GOOS != "windows" {
		if _, err := os.Lstat("/dev/null"); err == nil && inspectFile(root, "/dev/null", false).ok {
			t.Fatal("special device accepted")
		}
	}
	for _, entry := range []struct{ src, dst, selected string }{
		{model, filepath.Join(root, "model-link.gguf"), "model-link.gguf"},
		{filepath.Dir(model), filepath.Join(root, "model-dir-link"), filepath.Join("model-dir-link", filepath.Base(model))},
	} {
		if err := os.Symlink(entry.src, entry.dst); err != nil {
			t.Logf("link creation unavailable: %v", err)
			continue
		}
		if inspectFile(root, entry.selected, true).ok {
			t.Fatal("link accepted")
		}
	}
	var out bytes.Buffer
	err := inspectOfflineCLI(&out, []string{"-inspect-offline"}, func() (string, error) {
		return exe, errors.New("absolute path and secret from operating system")
	})
	if err == nil || strings.Contains(err.Error(), "secret") || out.Len() != 0 {
		t.Fatal("launcher error was not redacted")
	}
}
