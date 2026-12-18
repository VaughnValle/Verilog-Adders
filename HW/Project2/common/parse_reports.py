"""Parse one Yosys/ABC synthesis run into metrics (PDF Phase II "Parser Requirements").

* fails closed: any missing metric raises ParseError (never a zero/default value)
* stores raw strings next to numeric values, with explicit units
* rejects a report whose top module or Liberty path differs from the experiment configuration
* area / cell count / cell mix come from `stat -json`; delay from ABC's `stime -p` line

Usage:  python3 common/parse_reports.py <stat.json> <yosys.log> <TOP> <LIBERTY_PATH>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

STIME = re.compile(r"ABC:\s+WireLoad\s*=.*?Gates\s*=\s*(\d+).*?Area\s*=\s*([\d.]+).*?Delay\s*=\s*([\d.]+)\s*ps")
FAILURE_PATTERNS = [
    (re.compile(r"is used but has no driver"), "undriven wire"),
    (re.compile(r"found logic loop|Found [1-9]\d* logic loops?", re.I), "logic loop"),
    (re.compile(r"^ERROR", re.M), "Yosys error"),
    (re.compile(r"multiple conflicting drivers", re.I), "conflicting drivers"),
]


class ParseError(RuntimeError):
    pass


def parse(stat_json: Path, yosys_log: Path, top: str, liberty: str) -> dict:
    stat_json, yosys_log = Path(stat_json), Path(yosys_log)
    if not stat_json.exists():
        raise ParseError(f"missing {stat_json}")
    if not yosys_log.exists():
        raise ParseError(f"missing {yosys_log}")
    log = yosys_log.read_text(errors="replace")
    data = json.loads(stat_json.read_text())

    # --- configuration checks -------------------------------------------------------------
    inv = data.get("invocation", "")
    if liberty not in inv:
        raise ParseError(f"stat.json was produced with a different Liberty file: {inv!r}")
    mods = data.get("modules", {})
    key = "\\" + top
    if key not in mods:
        raise ParseError(f"top module {top} not in stat.json (found {list(mods)})")
    if len(mods) != 1:
        raise ParseError(f"expected a single flattened module, found {list(mods)}")
    m = mods[key]

    # --- failure patterns in the log ------------------------------------------------------
    problems = [name for pat, name in FAILURE_PATTERNS if pat.search(log)]
    if problems:
        raise ParseError("synthesis log reports: " + ", ".join(sorted(set(problems))))

    # --- metrics (fail closed) ------------------------------------------------------------
    for f in ("area", "num_cells", "num_cells_by_type"):
        if f not in m:
            raise ParseError(f"stat.json lacks '{f}'")
    stime = STIME.findall(log)
    if not stime:
        raise ParseError("no ABC `stime -p` line with 'Area = ... Delay = ... ps' in the Yosys log")
    gates_raw, abc_area_raw, delay_raw = stime[-1]
    stime_line = [l for l in log.splitlines() if STIME.search(l)][-1].strip()
    area = float(m["area"])
    cells = int(m["num_cells"])
    if area <= 0 or cells <= 0:
        raise ParseError(f"non-positive metric: area={area} cells={cells}")
    return {
        "area": {"value": round(area, 3), "unit": "um^2 (sum of Liberty cell areas)",
                 "raw": f'"area": {m["area"]}', "source": "stat -liberty -json"},
        "delay": {"value": round(float(delay_raw), 2), "unit": "ps",
                  "raw": stime_line, "source": "ABC stime -p"},
        "cell_count": {"value": cells, "unit": "cells", "raw": f'"num_cells": {m["num_cells"]}',
                       "source": "stat -json"},
        "cell_mix": dict(sorted(m["num_cells_by_type"].items())),
        "abc_gates": int(gates_raw),
        "abc_area": float(abc_area_raw),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(parse(*sys.argv[1:5]), indent=2))
    except ParseError as e:
        print("PARSE FAILURE:", e)
        sys.exit(1)
