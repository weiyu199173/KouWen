"""Actual linked Windows owner negative entry fixtures. No native owner,
screen, microphone, clipboard, model, input action or user profile is opened.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

_ENV_ALLOW={"SYSTEMROOT","WINDIR","PATH","TEMP","TMP"}

def verify(executable: Path) -> None:
    if sys.platform != "win32":
        raise RuntimeError("linked Windows owner entry fixture requires Windows")
    if not executable.is_file() or executable.suffix.lower() != ".exe":
        raise ValueError("actual linked Windows owner executable required")
    exe=str(executable.resolve())
    # No application or provider credentials, task/consent data or profile.
    env={k:v for k,v in os.environ.items() if k.upper() in _ENV_ALLOW}
    def expect(result,code,detail):
        if result.returncode!=code or detail not in result.stderr:
            raise RuntimeError(f"owner entry refused incorrectly: exit {result.returncode}")
    result=subprocess.run([exe],input=b"",capture_output=True,env=env,timeout=10)
    expect(result,2,b"private native owner requires --owner-pipe")
    # A real regular file is not an inherited private pipe; refuse before
    # parsing any content. A real pipe with an invalid first control is the
    # second, distinct negative entry check; it must never create an owner.
    with tempfile.TemporaryFile() as ordinary_file:
        result=subprocess.run([exe,"--owner-pipe"],stdin=ordinary_file,
                              capture_output=True,env=env,timeout=10)
    expect(result,1,b"private inherited native pipes required")
    result=subprocess.run([exe,"--owner-pipe"],input=b'{"kind":"stop"}\n',
                          capture_output=True,env=env,timeout=10)
    expect(result,1,b"expected the App's initial open selection")
    print("Linked Windows owner entry: 3/3 negative software fixtures passed (no owner opened)")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("executable",type=Path)
    verify(parser.parse_args().executable)
