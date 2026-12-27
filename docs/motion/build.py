"""Build the public motion page and Horizon browser renderer from canonical source."""
from pathlib import Path

here = Path(__file__).resolve().parent
repo = here.parents[1]
site = repo / "site"
page = (here / "index.html").read_text(encoding="utf-8")
for name in ("model.js", "studio.js"):
    page = page.replace(f'<script src="{name}"></script>',
                        "<script>" + (here / name).read_text(encoding="utf-8") + "</script>")
(site / "motion.html").write_text(page, encoding="utf-8")
(site / "horizon.js").write_text((here / "model.js").read_text(encoding="utf-8") + "\n" +
                                 (here / "host.js").read_text(encoding="utf-8"), encoding="utf-8")
