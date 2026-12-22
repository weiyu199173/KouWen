package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"time"
)

type config struct {
	mode, modelPath, enginePath, endpoint, remoteModel string
	threads, ctxSize                                   int
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "虚空叩问:", err)
		os.Exit(1)
	}
}

func run() error {
	// Route even malformed inspection requests away from normal startup.
	// This happens before timers, listeners, child processes or API keys.
	if inspectionRequested(os.Args[1:]) {
		return inspectOfflineCLI(os.Stdout, os.Args[1:], os.Executable)
	}
	exe, err := os.Executable()
	if err != nil {
		return errors.New("无法定位便携程序")
	}
	if real, e := filepath.EvalSymlinks(exe); e == nil {
		exe = real
	}
	root := filepath.Dir(exe)
	modelDefault, engineDefault := defaultLocalPaths()
	var c config
	flag.Bool("inspect-offline", false, "只读预检本机模型与引擎文件；不启动服务")
	var streamPreview bool
	flag.BoolVar(&streamPreview, "stream-preview", false, "实验：离线回复逐步显示；默认关闭")
	flag.StringVar(&c.mode, "mode", "offline", "offline 本地推理；online 明确启用远程")
	flag.StringVar(&c.modelPath, "model", modelDefault, "可信本地 GGUF，便携目录相对路径或绝对路径")
	flag.StringVar(&c.enginePath, "engine", engineDefault, "可信 llama-server 可执行文件")
	flag.StringVar(&c.endpoint, "endpoint", "", "仅在线模式：完整 HTTPS /…/chat/completions URL")
	flag.StringVar(&c.remoteModel, "remote-model", "", "仅在线模式：供应商的模型标识")
	flag.IntVar(&c.threads, "threads", min(4, runtime.NumCPU()), "本地 CPU 线程数（1–32）")
	flag.IntVar(&c.ctxSize, "ctx", 2048, "本地推理上下文（1024–32768）")
	flag.Parse()
	if flag.NArg() != 0 {
		return errors.New("不接受位置参数；使用 -h 查看参数")
	}

	if streamPreview && c.mode != "offline" {
		return errors.New("流式预览只适用于离线模式")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	var b backend
	var dead <-chan struct{}
	client := newClient()
	defer client.CloseIdleConnections()
	if c.mode == "offline" {
		if c.endpoint != "" || c.remoteModel != "" {
			return errors.New("离线模式不接受在线参数；不会切换到网络")
		}
		if c.threads < 1 || c.threads > 32 || c.ctxSize < 1024 || c.ctxSize > 32768 {
			return errors.New("本地线程数或上下文超出范围")
		}
		b, dead, err = startLocal(ctx, root, c, client)
	} else if c.mode == "online" {
		explicitLocal := false
		flag.Visit(func(f *flag.Flag) {
			if f.Name == "engine" || f.Name == "model" || f.Name == "ctx" || f.Name == "threads" {
				explicitLocal = true
			}
		})
		if explicitLocal {
			return errors.New("在线模式不接受本地模型或引擎参数")
		}
		b, err = onlineBackend(c.endpoint, c.remoteModel, os.Getenv("VOID_API_KEY"), client)
	} else {
		return errors.New("模式必须是 offline 或 online")
	}
	if err != nil {
		return err
	}
	defer func() {
		stop()
		if dead != nil {
			<-dead
		}
	}()
	ln, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		return errors.New("无法监听本机回环地址")
	}
	defer ln.Close()
	app, err := newApp(ln.Addr().String(), c.mode, b)
	if err != nil {
		return err
	}
	app.streamPreview = streamPreview
	srv := &http.Server{
		Handler: app, ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second,
		WriteTimeout: 135 * time.Second, IdleTimeout: 30 * time.Second, MaxHeaderBytes: 8192,
		BaseContext: func(net.Listener) context.Context { return ctx },
	}
	defer srv.Close()
	done := make(chan error, 1)
	go func() { done <- srv.Serve(ln) }()
	fmt.Println("虚空叩问 ·", map[string]string{"offline": "离线 · 仅本机", "online": "在线 · 每次发送需确认"}[c.mode])
	fmt.Println("在浏览器打开:", app.origin+"/")
	fmt.Println("按 Ctrl+C 退出。关闭浏览器标签页不会停止程序。")
	select {
	case <-ctx.Done():
		return nil
	case <-dead:
		if ctx.Err() != nil {
			return nil
		}
		return errors.New("本地推理引擎已停止；重新启动程序可重试")
	case err := <-done:
		if errors.Is(err, http.ErrServerClosed) || ctx.Err() != nil {
			return nil
		}
		return errors.New("本地界面服务停止")
	}
}

func portablePath(root, p string) (string, error) {
	if p == "" {
		return "", errors.New("未提供便携文件路径")
	}
	if filepath.IsAbs(p) {
		return filepath.Clean(p), nil
	}
	if !filepath.IsLocal(p) {
		return "", errors.New("相对路径必须位于便携目录")
	}
	return filepath.Join(root, p), nil
}

func regularFile(p string) bool {
	s, err := os.Stat(p)
	return err == nil && s.Mode().IsRegular()
}

func validGGUF(p string) bool {
	if !strings.EqualFold(filepath.Ext(p), ".gguf") || !regularFile(p) {
		return false
	}
	f, err := os.Open(p)
	if err != nil {
		return false
	}
	defer f.Close()
	return hasGGUFMagic(f)
}

func hasGGUFMagic(r io.Reader) bool {
	var magic [4]byte
	_, err := io.ReadFull(r, magic[:])
	return err == nil && string(magic[:]) == "GGUF"
}

func token(n int) (string, error) {
	raw := make([]byte, n)
	if _, err := rand.Read(raw); err != nil {
		return "", err
	}
	return hex.EncodeToString(raw), nil
}

// The child starts with a minimal environment: no proxy, cloud keys, loader
// overrides, or LLAMA_ARG_* environment settings. No shell is involved.
func childEnv() []string {
	env := []string{}
	for _, k := range []string{"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"} {
		if v, ok := os.LookupEnv(k); ok {
			env = append(env, k+"="+v)
		}
	}
	return env
}

func startLocal(ctx context.Context, root string, c config, client *http.Client) (backend, <-chan struct{}, error) {
	bad := func(s string) (backend, <-chan struct{}, error) { return backend{}, nil, errors.New(s) }
	engine, err := portablePath(root, c.enginePath)
	if err != nil || !regularFile(engine) {
		return bad("未找到可信 llama-server；请检查 -engine")
	}
	model, err := portablePath(root, c.modelPath)
	if err != nil || !validGGUF(model) {
		return bad("未找到可读且具有 GGUF 文件头的模型；请检查 -model")
	}
	// llama-server needs a numeric port, not an inherited socket. Release
	// this ephemeral reservation immediately before start; never fall back
	// to an arbitrary listener if process startup/authentication fails.
	reserved, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		return bad("无法为本地引擎选择端口")
	}
	port := reserved.Addr().(*net.TCPAddr).Port
	defer reserved.Close()
	key, err := token(32)
	if err != nil {
		return bad("无法创建本地引擎密钥")
	}
	dir, err := os.MkdirTemp("", "void-engine-")
	if err != nil {
		return bad("无法创建本地临时目录")
	}
	keyFile := filepath.Join(dir, "key")
	if err := os.WriteFile(keyFile, []byte(key+"\n"), 0600); err != nil {
		os.RemoveAll(dir)
		return bad("无法写入本地引擎临时密钥")
	}
	cmd := exec.CommandContext(ctx, engine, "--host", "127.0.0.1", "--port", strconv.Itoa(port),
		"--model", model, "--alias", "void-local", "--n-gpu-layers", "0",
		"--threads", strconv.Itoa(c.threads), "--ctx-size", strconv.Itoa(c.ctxSize), "--parallel", "1",
		"--offline", "--no-webui", "--no-ui-mcp-proxy", "--reasoning", "off", "--api-key-file", keyFile)
	cmd.Dir, cmd.Env = filepath.Dir(engine), childEnv()
	reserved.Close()
	if err = cmd.Start(); err != nil {
		os.RemoveAll(dir)
		return bad("无法运行本地引擎；检查对应系统、CPU、权限和附带库")
	}
	dead := make(chan struct{})
	go func() {
		_ = cmd.Wait()
		os.RemoveAll(dir)
		close(dead)
	}()
	base := "http://127.0.0.1:" + strconv.Itoa(port)
	b := backend{endpoint: base + "/v1/chat/completions", key: key, model: "void-local", client: client}
	startup, cancel := context.WithTimeout(ctx, 150*time.Second)
	defer cancel()
	poll := time.NewTicker(300 * time.Millisecond)
	defer poll.Stop()
	fmt.Println("正在载入本地 GGUF；首次启动可能需要一些时间。")
	for {
		select {
		case <-startup.Done():
			_ = cmd.Process.Kill()
			<-dead
			return bad("本地引擎未能及时就绪；未连接互联网")
		case <-dead:
			return bad("本地引擎提前退出；请核对 GGUF、CPU 兼容性或受支持的 llama-server 版本")
		case <-poll.C:
			if engineReady(startup, client, base, key) {
				return b, dead, nil
			}
		}
	}
}

func engineReady(ctx context.Context, client *http.Client, base, key string) bool {
	ctx, cancel := context.WithTimeout(ctx, time.Second)
	defer cancel()
	get := func(path, auth string) int {
		method := http.MethodGet
		if path == "/v1/chat/completions" {
			method = http.MethodPost
		}
		req, err := http.NewRequestWithContext(ctx, method, base+path, nil)
		if err != nil {
			return 0
		}
		if auth != "" {
			req.Header.Set("Authorization", "Bearer "+auth)
		}
		resp, err := client.Do(req)
		if err != nil {
			return 0
		}
		defer resp.Body.Close()
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
		return resp.StatusCode
	}
	return get("/health", "") == http.StatusOK &&
		get("/v1/chat/completions", "") == http.StatusUnauthorized &&
		get("/v1/models", key) == http.StatusOK
}
