#!/usr/bin/env bash
set -euo pipefail
candidate=$(cd "$(dirname "$0")" && pwd)
engine="$candidate/../../computer-engine-next"
export UP=$(realpath "${UP:?Set UP to the pinned Freefall checkout}")
stage=$(mktemp -d)
export stage
(cd "$engine" && python3 -B -c '
import os
from computer_engine.runtime import prepare_engine as p
p.UP = p.Path(os.environ["UP"])
p.prepare(p.Path(os.environ["stage"]) / "engine")')
export HOME="$stage"
src="$stage/engine/src"
cp "$candidate"/src/computer_engine/runtime/*.py "$src/computer_engine/runtime/"
PYTHONPATH="$src:$engine" python3 -B -m unittest discover -s "$engine/tests" -p '*regression.py'
if [[ -z "${CHECKPOINT:-}" ]]; then
    PYTHONPATH="$src:$UP/tests" python3 -B -m unittest discover -s "$candidate/tests"
    exit
fi
# Checkpoint speech is experimental. Overlay it only after the legacy run.
cp "$CHECKPOINT"/brain_candidate/src/computer_engine/speech/*.py "$src/computer_engine/speech/"
mkdir "$stage/tests"
cp "$CHECKPOINT"/brain_candidate/tests/test_cloud_final.py "$stage/tests/"
cp "$candidate"/{tests,checkpoint_tests}/test_*.py "$stage/tests/"
PYTHONPATH="$src:$UP/tests" python3 -B -m unittest discover -s "$stage/tests"
