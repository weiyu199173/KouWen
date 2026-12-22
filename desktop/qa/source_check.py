"""Run the no-device desktop source checks with CPython 3.12."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "desktop.native.launcher_startup_test",
    "desktop.native.test_stop_projection",
    "desktop.native.test_reminder_tray",
    "desktop.test_host.HostTest.test_snoozed_reminder_notifies_at_new_time_without_replaying_old_occurrence",
    "desktop.voice.test_wake",
    "desktop.voice.test_kws_policy",
)
SOURCE_CHECK = """
from pathlib import Path
from desktop import host

sources = sorted(Path('desktop').rglob('*.py'))
if not sources:
    raise SystemExit('No Python files under desktop/')
for path in sources:
    compile(path.read_bytes(), str(path), 'exec')
if not host.ASSETS:
    raise SystemExit('Host does not declare any required assets')
for filename, _ in host.ASSETS.values():
    path = host.WEB / filename
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f'Missing or empty required asset: {filename}')
print(f'{len(sources)} Python sources compiled; {len(host.ASSETS)} required assets present')
"""


def main():
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Use CPython 3.12 for this check.")
    for args in (
        ("-c", SOURCE_CHECK),
        ("-m", "desktop.host", "--help"),
        ("-m", "unittest", "-v", *MODULES),
    ):
        result = subprocess.run([sys.executable, "-E", "-s", "-B", *args], cwd=ROOT)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
