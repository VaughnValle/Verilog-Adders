"""Render coverage/coverage_history.json as a markdown table (report requirement: pattern count
and metrics by iteration).  Usage:  python3 scripts/coverage_table.py <ARCH_DIR>
Writes <ARCH_DIR>/coverage/coverage_history.md and prints it."""
import json
import sys
from pathlib import Path


def pct(m):
    return "n/a" if not m or m.get("percent") is None else f"{m['percent']:.1f}% ({m['hit']}/{m['total']})"


def main(arch_dir):
    d = Path(arch_dir)
    hist = json.loads((d / "coverage" / "coverage_history.json").read_text())
    func = any("functional" in h for h in hist)
    head = ["Iter", "Patterns", "Line", "Toggle 0→1", "Toggle 1→0", "Comb"]
    if func:
        head += [k for k in hist[0]["functional"] if k != "model"]
    head += ["Uncovered toggle sigs", "Uncovered comb exprs"]
    rows = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for h in hist:
        m = h["instance_level"]
        r = [str(h["iteration"]), str(h["pattern_count"]), pct(m.get("line")), pct(m.get("toggle_0to1")),
             pct(m.get("toggle_1to0")), pct(m.get("comb"))]
        if func:
            r += [pct(v) for k, v in h["functional"].items() if k != "model"]
        r += [str(h["uncovered_toggle_signals"]), str(h["uncovered_comb_expressions"])]
        rows.append("| " + " | ".join(r) + " |")
    md = (f"# Coverage history — {d.name}\n\nInstance-level Covered metrics"
          + (" plus functional coverage" if func else "") + " per refinement iteration "
          "(iteration 0 = LLM-only initial patterns). Source: `coverage_history.json`.\n\n"
          + "\n".join(rows) + "\n")
    (d / "coverage" / "coverage_history.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main(sys.argv[1])
