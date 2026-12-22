package main

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"runtime"
	"strings"
)

func defaultLocalPaths() (model, engine string) {
	name := "llama-server"
	if runtime.GOOS == "windows" {
		name += ".exe"
	}
	return filepath.Join("models", "model.gguf"), filepath.Join("runtime", name)
}

// Inspect is a separate code path, not a dry-run mode inside the launcher.
// Deliberately also catch '=false' and malformed values: a typo must not
// start the regular app instead of inspecting it.
func inspectionRequested(args []string) bool {
	for _, arg := range args {
		key, _, _ := strings.Cut(arg, "=")
		if key == "-inspect-offline" || key == "--inspect-offline" {
			return true
		}
	}
	return false
}

func inspectOfflineCLI(out io.Writer, args []string, launcher func() (string, error)) error {
	flags := flag.NewFlagSet("inspect-offline", flag.ContinueOnError)
	// The flag package otherwise prints invalid arguments verbatim.
	flags.SetOutput(io.Discard)
	modelDefault, engineDefault := defaultLocalPaths()
	inspect := flags.Bool("inspect-offline", false, "")
	mode := flags.String("mode", "offline", "")
	model := flags.String("model", modelDefault, "")
	engine := flags.String("engine", engineDefault, "")
	if flags.Parse(args) != nil || flags.NArg() != 0 || !*inspect || *mode != "offline" {
		return errors.New("离线预检仅接受启用的 -inspect-offline、可选 -mode offline、-model 和 -engine；未启动")
	}

	exe, err := launcher()
	if err != nil || !ordinaryPath(exe) || !filepath.IsAbs(exe) {
		return errors.New("无法安全定位启动器所在目录；请从普通本机路径直接启动预检")
	}
	// For inspection, don't chase the executable path or any path
	// components through a symlink. Normal startup remains unchanged.
	li, err := inspectStat(exe)
	if err != nil || !li.Mode().IsRegular() {
		return errors.New("启动器路径不是可核对的普通本机路径；请从实际文件位置启动预检")
	}
	root := filepath.Dir(exe)
	modelResult := inspectFile(root, *model, true)
	engineResult := inspectFile(root, *engine, false)
	if _, err := fmt.Fprintf(out, "虚空叩问 · 离线文件预检（未启动应用服务）\n"+
		"启动器构建目标：%s/%s\n"+
		"引擎（%s）：%s\n"+
		"模型（%s）：%s\n"+
		"这里只检查文件，未验证模型身份、完整性、签名、安全性、速度或旧系统兼容性。\n",
		runtime.GOOS, runtime.GOARCH, engineResult.kind, engineResult.detail,
		modelResult.kind, modelResult.detail); err != nil {
		return errors.New("无法写入预检报告")
	}
	if !modelResult.ok || !engineResult.ok {
		return errors.New("离线文件预检未通过；根据上方提示核对文件和权限")
	}
	return nil
}

type inspected struct {
	kind, detail string
	ok           bool
}

var (
	errInspectPath = errors.New("拒绝链接、特殊文件或非普通目录")
	errInspectLong = errors.New("路径层级太多，未检查")
)

func ordinaryPath(s string) bool {
	// No UNC, Windows device namespaces, URL-like paths, or NUL characters.
	if s == "" || len(s) > 4096 || strings.ContainsRune(s, 0) ||
		strings.Contains(s, "://") || strings.HasPrefix(strings.ReplaceAll(s, "\\", "/"), "//") {
		return false
	}
	if runtime.GOOS == "windows" {
		volume := filepath.VolumeName(s)
		if volume != "" {
			return len(volume) == 2 && filepath.IsAbs(s) &&
				filepath.IsLocal(strings.TrimLeft(s[len(volume):], "\\/"))
		}
	}
	return true
}

// Walk parent components with Lstat before opening the named file. This is
// cautious handling of a trusted layout, not a race-free filesystem sandbox.
func inspectStat(path string) (fs.FileInfo, error) {
	parts := []string{path}
	for {
		current := parts[len(parts)-1]
		parent := filepath.Dir(current)
		if current == parent {
			break
		}
		if len(parts) >= 128 {
			return nil, errInspectLong
		}
		parts = append(parts, parent)
	}
	for i := len(parts) - 1; i >= 0; i-- {
		info, err := os.Lstat(parts[i])
		if err != nil {
			return nil, err
		}
		if i == 0 && !info.Mode().IsRegular() || i != 0 && (!info.IsDir() || info.Mode()&fs.ModeSymlink != 0) {
			return nil, errInspectPath
		}
		if i == 0 {
			return info, nil
		}
	}
	return nil, errInspectPath
}

func inspectFailure(err error) string {
	switch {
	case errors.Is(err, fs.ErrNotExist):
		return "文件或目录不存在"
	case errors.Is(err, fs.ErrPermission):
		return "没有读取权限"
	case errors.Is(err, errInspectPath), errors.Is(err, errInspectLong):
		return err.Error() // only our own fixed messages, never *os.PathError
	default:
		return "无法读取普通文件"
	}
}

func inspectFile(root, choice string, isModel bool) inspected {
	r := inspected{kind: "相对启动器的路径（已隐藏）"}
	if filepath.IsAbs(choice) {
		r.kind = "绝对路径（已隐藏）"
	}
	if !ordinaryPath(choice) || !ordinaryPath(root) {
		r.detail = "拒绝空路径、网址、共享路径或设备路径"
		return r
	}
	p, err := portablePath(root, choice)
	if err != nil || !filepath.IsAbs(p) || !ordinaryPath(p) {
		r.detail = "路径无效；相对路径必须位于启动器目录内"
		return r
	}
	before, err := inspectStat(p)
	if err != nil {
		r.detail = inspectFailure(err)
		return r
	}
	f, err := os.Open(p)
	if err != nil {
		r.detail = inspectFailure(err)
		return r
	}
	defer f.Close()
	after, err := f.Stat()
	if err != nil || !after.Mode().IsRegular() || !os.SameFile(before, after) {
		r.detail = "打开后文件类型或身份变更，拒绝继续"
		return r
	}
	if !isModel {
		r.detail = "普通文件，可打开读取；未执行"
		r.ok = true
		return r
	}
	size := after.Size()
	switch {
	case !strings.EqualFold(filepath.Ext(p), ".gguf"):
		r.detail = fmt.Sprintf("可读，%d 字节；后缀不是 .gguf，未读文件头", size)
	case size < 4:
		r.detail = fmt.Sprintf("可读，%d 字节；短于 4 字节的 GGUF 魔数", size)
	case !hasGGUFMagic(f):
		r.detail = fmt.Sprintf("可读，%d 字节；首 4 字节不是可读的 GGUF 魔数", size)
	default:
		r.detail = fmt.Sprintf("可读，%d 字节；首 4 字节为 GGUF（不验证其余内容）", size)
		r.ok = true
	}
	return r
}
