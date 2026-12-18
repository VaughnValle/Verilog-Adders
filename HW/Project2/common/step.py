#!/usr/bin/env python3
"""Advance one track of the LLM loop by one step.

    python3 common/step.py <ARCH> <area|delay> [--max-iters 5]

If the newest iteration has a response but no result, evaluate it (this may produce a syntax-repair
attempt). If it has a result and fewer than --max-iters proposals exist, prepare the next iteration.
Prints NEXT <llm_input.md> when an LLM answer is needed, or TRACK_DONE.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F

ap = argparse.ArgumentParser()
ap.add_argument("arch")
ap.add_argument("track")
ap.add_argument("--max-iters", type=int, default=5)
a = ap.parse_args()
rc = str(F.ROOT / "common" / "run_candidate.py")
tdir = F.ROOT / a.arch / f"{a.track}_track"
iters = sorted(tdir.glob("iter_*")) if tdir.exists() else []


def run(*args):
    p = subprocess.run([sys.executable, rc, *args], cwd=F.ROOT, capture_output=True, text=True)
    print(p.stdout.strip() or p.stderr.strip())
    return p.stdout


if iters and not (iters[-1] / "result.json").exists():
    it = int(iters[-1].name.split("_")[1])
    out = run("evaluate", a.arch, a.track, str(it))
    if "NEEDS_RESPONSE" in out:
        print("NEXT", out.split("NEEDS_RESPONSE")[-1].strip())
        sys.exit(0)
n = len(sorted(tdir.glob("iter_*"))) if tdir.exists() else 0
if n >= a.max_iters:
    print("TRACK_DONE")
    sys.exit(0)
out = run("prepare", a.arch, a.track, str(n))
print("NEXT", out.split("NEEDS_RESPONSE")[-1].strip())
