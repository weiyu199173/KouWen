"""Read-only Chromium QA for the repository's own Atlas page.

No native foreground authority, editor process, desktop execution, or microphone.
Use a trusted sandbox-enabled Chromium binary in an isolated QA environment.
"""
import os
from pathlib import Path

from .linux_atlas_selection import AtlasOwner, Lease, Selected


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def run():
    chromium = Path(os.environ.get("XK_CHROMIUM", ""))
    if (not chromium.is_absolute() or not chromium.is_file() or not os.access(chromium, os.X_OK)
            or chromium.name not in {"chrome", "chromium", "google-chrome", "google-chrome-stable", "chrome-headless-shell"}):
        raise SystemExit("Set XK_CHROMIUM to the absolute path of a trusted Chromium executable.")
    for case in ("read", "switch", "change"):
        owner = AtlasOwner(chromium, headless=True)
        try:
            check(owner.start(), "sandboxed fixture browser did not start")
            check(owner.read() is None and not owner.synthetic_click_for_negative(),
                  "untrusted DOM click selected a record")
            picked = owner.click("atlas-lake")
            lease = owner.freeze()
            check(type(picked) is Selected and type(lease) is Lease, "expected an owned selection")
            check(lease.source == picked and owner.current(lease), "selection is no longer current")
            check(all(word in picked.body for word in ("镜湖", "ST-047", "12.50")),
                  "visible selected record did not match the fixture")
            if case == "switch":
                newer = owner.click("atlas-bridge")
                again = owner.click("atlas-lake")
                check(newer is not None and again is not None and newer.row == "atlas-bridge"
                      and again.body == picked.body, "switch/reselection did not complete")
                check(again.generation > picked.generation and not owner.current(lease),
                      "reselection retained an obsolete lease")
            if case == "change":
                check(owner.mutate_for_negative() and not owner.current(lease),
                      "a modified document retained an obsolete lease")
        finally:
            check(owner.close(), "could not verify test browser closure")
        print(f"PASS Chromium local Atlas selection: {case}; no native target or writes", flush=True)


if __name__ == "__main__":
    run()
