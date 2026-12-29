"""Build the public motion page and Horizon browser renderer from canonical source."""
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
repo = here.parents[1]
site = repo / "site"
desktop = (repo / "desktop/pet/web/horizon.js").read_text(encoding="utf-8")
model, delimiter, _ = desktop.partition("// Only the existing receipt-based visual projection drives actual status.")
assert delimiter and model.rstrip().endswith("})(typeof module==='object'?module.exports:window);")
(here / "model.js").write_text(model.rstrip() + "\n", encoding="utf-8")
page = (here / "index.html").read_text(encoding="utf-8")
for name in ("model.js", "studio.js"):
    page = page.replace(f'<script src="{name}"></script>',
                        "<script>" + (here / name).read_text(encoding="utf-8") + "</script>")
(site / "motion.html").write_text(page, encoding="utf-8")
(site / "horizon.js").write_text((here / "model.js").read_text(encoding="utf-8") + "\n" +
                                 (here / "host.js").read_text(encoding="utf-8"), encoding="utf-8")

# The official DSH appearance studio is also a derived consumer; never maintain a second optical model.
subprocess.run([sys.executable, str(repo / "packages/dsh-appearance-settings/build_motion_studio.py")], check=True)
