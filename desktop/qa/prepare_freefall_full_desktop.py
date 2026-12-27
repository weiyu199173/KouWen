#!/usr/bin/env python3
"""Prepare the actual pinned Freefall Linux Drive adapter, without touching the gitlink.

No device/API/desktop access, install, git fetch, or network. With --test,
requires an already installed toolchain/dependency cache and compiles/tests only
its native library offline; no executable or new desktop permission is launched.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

COMMIT = 'a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a'
TREE = '6769dd6b904392d29df7d05a279672c158c97f16'
LOCK = 'a631ee53c23e887882c9739359e6c2b0f86cb98e'
REPO = Path(__file__).resolve().parents[2]
PATCHES = (REPO / 'desktop/native/freefall/full-desktop-drive.patch',
           REPO / 'desktop/native/freefall/full-desktop-worker.patch',
           REPO / 'desktop/native/freefall/full-desktop-restore.patch')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, help='Existing materialized pinned Freefall Git source')
    cli.add_argument('destination', type=Path, help='New writable scratch path (must not exist)')
    cli.add_argument('--test', action='store_true', help='Compile and run only offline native software tests')
    build=cli.add_mutually_exclusive_group()
    build.add_argument('--build-worker',action='store_true',help='Build the offline native worker executable (does not start it)')
    build.add_argument('--build-original-client',action='store_true',help='Build the original Freefall Client Linux host actor offline (does not start it)')
    args = cli.parse_args()
    source, dest = args.source.resolve(), args.destination.resolve()
    try:
        if dest.exists() or source == dest or source in dest.parents:
            raise ValueError('Choose a new directory outside the Freefall source tree.')
        for ref, expected in [('HEAD', COMMIT), ('HEAD^{tree}', TREE), ('HEAD:clients/Cargo.lock', LOCK)]:
            actual = subprocess.check_output(['git', '-C', str(source), 'rev-parse', ref], text=True).strip()
            if actual != expected:
                raise ValueError('The existing source does not match the exact Freefall lock.')
        dest.mkdir(mode=0o700, parents=False)
        with tempfile.TemporaryFile() as archive:
            subprocess.run(['git','-C',str(source),'archive',COMMIT], stdout=archive, check=True)
            archive.seek(0)
            with tarfile.open(fileobj=archive) as tf:
                tf.extractall(dest, filter='data')
        patches=PATCHES+(REPO/'desktop/native/freefall/original-client-actor.patch',
                         REPO/'desktop/native/freefall/original-client-closed-witness.patch',
                         REPO/'desktop/native/freefall/original-client-preopen-release.patch') if args.build_original_client else PATCHES
        for patch in patches:
            subprocess.run(['git','apply','--check',str(patch)],cwd=dest,check=True)
            subprocess.run(['git','apply',str(patch)],cwd=dest,check=True)
        actual_lock = subprocess.check_output(['git','hash-object',str(dest/'clients/Cargo.lock')],text=True).strip()
        if actual_lock != LOCK:
            raise ValueError('Unexpected Cargo.lock change.')
        print('Prepared locked Freefall library; original gitlink unchanged.',flush=True)
        if args.test:
            env = os.environ.copy()
            for k in ('DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS'):
                env.pop(k,None)
            base=['cargo','test','--offline','--locked','--manifest-path',str(dest/'clients/Cargo.toml'),'-p','freefall-linux','--features','pipewire','--lib']
            for pattern in ('desktop_drive::tests','frames::tests','portal::tests','input::tests'):
                subprocess.run(base+[pattern,'-q'],env=env,check=True)
            subprocess.run(base[:-1]+['--bin','kouwen-freefall-drive','-q'],env=env,check=True)
        if args.build_worker or args.build_original_client:
            binary='kouwen-freefall-original-client' if args.build_original_client else 'kouwen-freefall-drive'
            subprocess.run(['cargo','build','--offline','--locked','--release','--manifest-path',str(dest/'clients/Cargo.toml'),'-p','freefall-linux','--features','pipewire','--bin',binary],check=True)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        cli.exit(1, f'Preparation did not finish: {exc}\nNo source download or device startup was attempted.\n')


if __name__ == '__main__':
    main()
