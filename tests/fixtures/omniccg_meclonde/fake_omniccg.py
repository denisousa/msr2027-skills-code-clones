#!/usr/bin/env python3
"""Fake OmniCCG CLI for tests: copies the files staged in $FAKE_OMNICCG_STAGE to where the real
OmniCCG writes them. `--help` lists the options the adapter checks for."""

import json
import os
import shutil
import sys
from pathlib import Path

if "--help" in sys.argv:
    print(
        "Options:\n  --since TEXT\n  --period [monthly|quarterly]\n  --every-days INTEGER\n"
        "  --commits FILE\n"
    )
    sys.exit(0)
if os.environ.get("FAKE_OMNICCG_FAIL"):
    print("detector crashed", file=sys.stderr)
    sys.exit(3)
config = json.loads(Path(sys.argv[sys.argv.index("--config") + 1]).read_text())
stage = Path(os.environ["FAKE_OMNICCG_STAGE"])
output, work = Path(config["output_path"]), Path(config["work_dir"])
base = work / Path(config["local_path"]).name
(base / "aggregated_results").mkdir(parents=True, exist_ok=True)
output.mkdir(parents=True, exist_ok=True)
shutil.copy(stage / "githistory.txt", base / "githistory.txt")
for pairs in stage.glob("meclonde-pairs-*.json"):
    shutil.copy(pairs, base / "aggregated_results" / pairs.name)
for name in ("ccg_data.xml", "ccg_metrics.xml", "meclonde-settings.json"):
    shutil.copy(stage / name, output / name)
(output / "config.seen.json").write_text(json.dumps(config))
