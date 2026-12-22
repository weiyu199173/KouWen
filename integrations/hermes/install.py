"""Export a self-contained user plugin, without enabling it or changing Hermes config."""
import argparse
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent


def install(plugins):
    target = plugins / "xukong-xieyue"
    target.mkdir(parents=True, exist_ok=False)
    for name in ("plugin.yaml", "__init__.py"):
        shutil.copyfile(HERE / target.name / name, target / name)
    shutil.copyfile(HERE / "LICENSE.hermes", target / "LICENSE.hermes")
    shutil.copyfile(HERE.parents[1] / "desktop/assistant/xieyue_source.py", target / "xieyue_source.py")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("plugins", type=Path, help="Hermes profile plugins directory")
    print(install(parser.parse_args().plugins))
