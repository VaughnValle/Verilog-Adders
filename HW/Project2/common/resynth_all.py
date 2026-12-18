#!/usr/bin/env python3
"""Re-run synthesis for both baselines and every candidate that passed the correctness gates, e.g. after
swapping in the course's copy of the Liberty file (a new experiment series).

    python3 common/resynth_all.py --series S2      # updates config series + liberty SHA-256 first

Correctness gates are not re-run: they do not depend on the library. Prompts are NOT regenerated, so
the report must state which library the prompts' metrics came from.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F

ap = argparse.ArgumentParser()
ap.add_argument("--series", required=True)
args = ap.parse_args()
cfg = F.load_config()
cfg["series"] = args.series
cfg["liberty_sha256"] = F.sha256(F.ROOT / cfg["liberty"])
F.save_config(cfg)
subprocess.run([sys.executable, "common/baseline.py", "calibrate"], cwd=F.ROOT, check=True)
subprocess.run([sys.executable, "common/baseline.py", "measure"], cwd=F.ROOT, check=True)
cfg = F.load_config()
for arch in F.ARCHS:
    b = json.loads((F.ROOT / arch / "baseline" / "metrics.json").read_text())
    for f in sorted((F.ROOT / arch).glob("*_track/iter_*/result.json")):
        r = json.loads(f.read_text())
        if not r.get("gates_passed"):
            continue
        att = f.parent / r["final_attempt"]
        s = F.synthesize(arch, att / "candidate.v", att)
        if s["status"] != "pass":
            r.update(gates_passed=False, classification="failed", reason=f"re-synthesis failed: {s.get('reason')}")
        else:
            m = s["metrics"]
            r["metrics"].update(area=m["area"]["value"], delay_ps=m["delay"]["value"],
                                cell_count=m["cell_count"]["value"], cell_mix=m["cell_mix"],
                                area_raw=m["area"]["raw"], delay_raw=m["delay"]["raw"])
            r["normalized"] = {"area": round(m["area"]["value"] / b["A0_um2"], 4),
                               "delay": round(m["delay"]["value"] / b["D0_ps"], 4)}
            r["synthesis"] = {k: v for k, v in s.items() if k != "metrics"}
            r["hashes"]["liberty"] = cfg["liberty_sha256"]
        r["series"] = args.series
        f.write_text(json.dumps(r, indent=2))
        print(f"{arch} {r['track']} iter_{r['iteration']:02d}: {r.get('metrics', {}).get('area')} / "
              f"{r.get('metrics', {}).get('delay_ps')}")
subprocess.run([sys.executable, "common/plot_pareto.py"], cwd=F.ROOT, check=True)
subprocess.run([sys.executable, "common/environment.py"], cwd=F.ROOT, check=True)
