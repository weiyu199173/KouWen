#!/usr/bin/env python3
"""Prepare the Linux x64 CPython 3.12 companion voice runtime during installation.

No microphone is opened, no API configuration is read, no service is started.
Run once from the joint installer, then use <runtime>/bin/python for the companion.
"""
import argparse
import ctypes.util
import platform
from pathlib import Path
import subprocess
import sys
import venv

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime",type=Path,required=True)
    parser.add_argument("--wheelhouse",type=Path,help="Optional verified offline wheel directory")
    args=parser.parse_args()
    if sys.platform!="linux" or platform.machine() not in ("x86_64","AMD64") or sys.version_info[:2]!=(3,12):
        parser.error("This lock supports Linux x64 CPython 3.12 only")
    if not ctypes.util.find_library("portaudio"):
        parser.error("Install the distribution's libportaudio2 package first")
    lock=Path(__file__).resolve().parents[1]/"desktop"/"voice"/"mic-requirements-linux-x64-py312.lock"
    if not lock.is_file(): parser.error("Verified voice lock missing")
    home=args.runtime.expanduser().resolve()
    if not (home/"pyvenv.cfg").is_file():
        if home.exists() and any(home.iterdir()): parser.error("Runtime must be an empty or existing venv directory")
        venv.EnvBuilder(system_site_packages=True,with_pip=True).create(home)
    python=home/"bin"/"python"
    command=[str(python),"-m","pip","--require-virtualenv","install","--no-input","--disable-pip-version-check","--only-binary=:all:","--require-hashes","-r",str(lock)]
    if args.wheelhouse:
        command+=["--no-index","--find-links",str(args.wheelhouse.resolve())]
    subprocess.run(command,check=True)
    subprocess.run([str(python),"-c","import gi,sounddevice,cffi; from importlib.metadata import version; assert version('sounddevice')=='0.5.6'; assert version('cffi')=='2.1.1'; assert version('pycparser')=='3.12'; sounddevice.get_portaudio_version(); print('Native voice runtime and GTK ready; no capture opened')"],check=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
