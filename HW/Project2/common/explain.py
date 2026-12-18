#!/usr/bin/env python3
"""Record the student-authored explanation of one candidate in its result.json (PDF Minimum
Candidate Record: "a short student-authored explanation of the proposed structural change").

    python3 common/explain.py CSkipA delay 4 "Moved to 2-3-4-4-3 blocks so ..."
    python3 common/explain.py --missing            # list candidates still lacking one
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TODO = "TODO(student)"

if sys.argv[1:2] == ["--missing"]:
    miss = [str(f.parent.relative_to(ROOT)) for f in sorted(ROOT.glob("*/*_track/iter_*/result.json"))
            if json.loads(f.read_text())["student_explanation"].startswith(TODO)]
    print(f"{len(miss)} candidate(s) without a student explanation:")
    print("\n".join("  " + m for m in miss))
    sys.exit(0)
arch, track, it, text = sys.argv[1], sys.argv[2], int(sys.argv[3]), " ".join(sys.argv[4:]).strip()
if not text:
    sys.exit("empty explanation")
f = ROOT / arch / f"{track}_track" / f"iter_{it:02d}" / "result.json"
r = json.loads(f.read_text())
r["student_explanation"] = text
f.write_text(json.dumps(r, indent=2))
print(f"recorded explanation for {arch} {track} iter_{it:02d}")
