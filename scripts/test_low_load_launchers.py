"""Fake packaged launchers; no server, real model, or platform executables."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import assemble_usb as a

STOCK = {"macos-intel":"Mac-Intel.command","macos-apple-silicon":"Mac-Apple-Silicon.command",
         "windows-x64":"Windows-Start.cmd","linux-x64":"Linux-Start.sh"}
MODEL=b"GGUF test fixture"
LICENSE=b"fake license"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(top):
    (top/"models").mkdir(parents=True)
    (top/"models/model.gguf").write_bytes(MODEL)
    for target in ("macos-intel","macos-apple-silicon"):
        child=top/"platforms"/target/"void"
        child.parent.mkdir(parents=True)
        child.write_text('#!/bin/sh\nprintf "%s\\n" "'+target+'" "$@"\n')
        child.chmod(0o755)
    for target in STOCK:
        a.launcher(top,target)
    a.low_load_launchers(top)


class LowLoad(unittest.TestCase):
    @unittest.skipUnless(os.name=="posix","shell tests use POSIX, not actual macOS")
    def test_mac_launchers_exact_args_and_ordinary_path(self):
        with tempfile.TemporaryDirectory() as d:
            wd=Path(d).resolve()
            top=wd/"移动盘 & ! (甲) `literal` %TEMP%"
            stage(top)
            model=top/"models/model.gguf"
            for target in ("macos-intel","macos-apple-silicon"):
                stock=top/STOCK[target]
                low=top/"Low-Load"/STOCK[target]
                wanted=["[Void] Offline low-load trial: context 1024; compute threads 2.",
                         target,"-mode","offline","-model",str(model),"-ctx","1024","-threads","2"]
                for path in (low,low.relative_to(wd)):
                    if not path.is_absolute():
                        path="./"+str(path)
                    result=subprocess.run([path],cwd=wd,env=dict(os.environ,CDPATH="/dev/null"),
                                          text=True,capture_output=True,check=True,timeout=8)
                    self.assertEqual(result.stderr,"")
                    self.assertEqual(result.stdout.splitlines(),wanted)
                self.assertEqual(subprocess.check_output([stock],cwd=wd,text=True,timeout=8).splitlines(),
                                 [target,"-model",str(model)])
            self.assertEqual(model.read_bytes(),MODEL)
            for needed in (model,top/"platforms/macos-intel/void"):
                hold=needed.with_suffix(".hold")
                needed.rename(hold)
                try:
                    result=subprocess.run([top/"Low-Load/Mac-Intel.command"],cwd=wd,
                                          text=True,capture_output=True,timeout=8)
                    self.assertEqual(result.returncode,1)
                    self.assertIn("Extract the entire USB kit",result.stderr)
                    self.assertNotIn("macos-intel",result.stdout)
                finally:
                    hold.rename(needed)

    def test_windows_static_command_shape(self):
        with tempfile.TemporaryDirectory() as d:
            top=Path(d); stage(top)
            stock=(top/STOCK["windows-x64"]).read_bytes()
            self.assertEqual(stock,b"@echo off\r\nsetlocal\r\n"+
                br'"%~dp0platforms\windows-x64\void.exe" -model "%~dp0models\model.gguf"'+
                b"\r\nif errorlevel 1 pause\r\n")
            data=(top/"Low-Load/Windows-Start.cmd").read_bytes()
            self.assertNotIn(b"\n",data.replace(b"\r\n",b""))
            lines=data.decode("ascii").splitlines()
            self.assertIn("setlocal DisableDelayedExpansion",lines)
            self.assertIn(r'set "APP=%~dp0..\platforms\windows-x64\void.exe"',lines)
            self.assertIn(r'set "MODEL=%~dp0..\models\model.gguf"',lines)
            self.assertIn('"%APP%" -mode offline -model "%MODEL%" -ctx 1024 -threads 2',lines)
            self.assertIn("exit /b %VOID_RC%",lines)

    def test_mock_pack_includes_three_launchers_in_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve(); src=base/"source"; fixtures=base/"inputs"
            for folder in ("packaging","docs"):
                (src/folder).mkdir(parents=True)
            (src/"packaging/model-catalog.json").write_text(json.dumps({"light":{
                "bytes":len(MODEL),"sha256":sha(MODEL),"license_sha256":sha(LICENSE)}}))
            (src/"docs/BINARY-NOTICES.txt").write_text("fake")
            (src/"docs/USB说明.md").write_text("synthetic")
            model,license_file=base/"model.gguf",base/"model.txt"
            model.write_bytes(MODEL); license_file.write_bytes(LICENSE)
            for target in STOCK:
                root=fixtures/f"xukong-kouwen-{target}-engineering"
                (root/"runtime").mkdir(parents=True)
                ext=".exe" if target=="windows-x64" else ""
                parts={"void"+ext:b"fake app","runtime/llama-server"+ext:b"fake engine"}
                for k,content in parts.items():
                    (root/k).write_bytes(content)
                (root/"SHA256SUMS").write_text("".join(f"{sha(b)}  {k}\n" for k,b in parts.items()))
            out=base/"test.zip"
            args=["assemble_usb.py","--artifacts",str(fixtures),"--output",str(out),
                  "--model",str(model),"--model-license",str(license_file),"--build-sha","a"*40]
            with patch.object(a,"ROOT",src),patch.object(sys,"argv",args),contextlib.redirect_stdout(io.StringIO()):
                a.main()
            prefix="Xukong-Kouwen-USB/"
            with zipfile.ZipFile(out) as z:
                sums=dict((k,h) for h,k in (line.split("  ",1) for line in z.read(prefix+"SHA256SUMS").decode().splitlines()))
                low={k for k in sums if k.startswith("Low-Load/")}
                self.assertEqual(low,{"Low-Load/"+STOCK[k] for k in STOCK if k!="linux-x64"})
                for path in low:
                    self.assertEqual(sums[path],sha(z.read(prefix+path)))
                    if path.endswith(".command"):
                        self.assertTrue(z.getinfo(prefix+path).external_attr>>16&0o111)
                self.assertEqual(z.read(prefix+"models/model.gguf"),MODEL)


if __name__=="__main__":
    unittest.main()
