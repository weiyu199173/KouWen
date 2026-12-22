#!/usr/bin/env python3
"""Integration fixture: inspect two fake files, never perform inference."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SECRET = "synthetic-key-must-not-print"
PRIVATE = "https://example.invalid/opaque-synthetic-path"


def run(binary, cwd, *args):
    env = os.environ.copy()
    env["VOID_API_KEY"] = SECRET
    proc = subprocess.run([str(binary), *args], cwd=cwd, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=12)
    assert SECRET not in proc.stdout + proc.stderr
    assert PRIVATE not in proc.stdout + proc.stderr
    assert str(binary.parent) not in proc.stdout + proc.stderr
    return proc


def main():
    app = Path(sys.argv[1]).resolve(strict=True)
    suffix = ".exe" if os.name == "nt" else ""
    with tempfile.TemporaryDirectory(prefix="离线预检 文件夹 ") as raw:
        root = Path(raw).resolve(strict=True)
        app_dir = root / "启动目录"
        other = root / "工作目录"
        app_dir.mkdir()
        other.mkdir()
        binary = app_dir / ("void" + suffix)
        shutil.copy2(app, binary)
        (app_dir / "runtime").mkdir()
        (app_dir / "models").mkdir()
        engine = app_dir / "runtime" / ("llama-server" + suffix)
        model = app_dir / "models" / "model.gguf"
        engine.write_bytes(b"non-executable test fixture")
        model.write_bytes(b"GGUFsynthetic")

        ok = run(binary, other, "-inspect-offline")
        assert ok.returncode == 0 and "首 4 字节为 GGUF" in ok.stdout and "未执行" in ok.stdout, ok
        assert ok.stderr == "", ok
        bad = run(binary, other, "-inspect-offline", "-mode", "online", "-endpoint", PRIVATE)
        assert bad.returncode == 1 and not bad.stdout and "未启动" in bad.stderr, bad
        model.write_bytes(b"GGU")
        short = run(binary, other, "--inspect-offline")
        assert short.returncode == 1 and "短于 4 字节" in short.stdout, short
        good_files = {p.relative_to(app_dir).as_posix() for p in app_dir.rglob("*") if p.is_file()}
        assert good_files == {binary.name, "runtime/" + engine.name, "models/model.gguf"}, good_files
        assert not list(other.iterdir()), "inspection wrote into current directory"
    print("PASS: built launcher inspects configured files only; output and errors are redacted; no extra files.")


if __name__ == "__main__":
    main()
