#!/usr/bin/env python3
"""Phase VI: per-architecture summary.csv, final classification, Pareto plot, best-area/best-delay RTL.

    python3 common/plot_pareto.py            # both architectures

Final classification is recomputed over ALL valid designs of the architecture (the per-iteration
classification in result.json only knew the designs that existed at that time):
  failed                - any gate failed (compile, regression, equivalence, guard, synthesis)
  constraint-violating  - valid, but breaks its own track constraint
  dominated             - valid, within constraint, but some other valid design (or the baseline) is
                          no worse in both metrics and strictly better in at least one
  accepted              - valid, within constraint, on the Pareto frontier
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F
import prefix_depth
import re


def structure(arch, rtl: Path) -> str:
    """Measured topology label (architecture claims need evidence, PDF section 2)."""
    if arch == "KSA":
        n, d = prefix_depth.analyse(rtl)
        return f"{n} prefix cells, depth {d}"
    code = rtl.read_text()
    spans = []
    for m in re.finditer(r"\b\w*[Ss]kip\w*\s*(?:#\s*\([^)]*\))?\s+\w+\s*\(([^;]*)\)\s*;", code):
        a = re.search(r"\.a\s*\(\s*a\s*\[(\d+):(\d+)\]", m.group(1))
        if a:
            spans.append(f"[{a.group(1)}:{a.group(2)}]")
    return f"{len(spans)} skip units {' '.join(spans)}" if spans else "skip units: see RTL"

ROOT = F.ROOT


def load(arch):
    rs = []
    for track in ("area", "delay"):
        for f in sorted((ROOT / arch / f"{track}_track").glob("iter_*/result.json")):
            rs.append(json.loads(f.read_text()))
    return rs


def summarize(arch, cfg):
    b = json.loads((ROOT / arch / "baseline" / "metrics.json").read_text())
    a0, d0 = b["A0_um2"], b["D0_ps"]
    rs = load(arch)
    valid = [r for r in rs if r.get("gates_passed") and r.get("metrics")]
    pts = [("baseline", a0, d0)] + [(f"{r['track']}/iter_{r['iteration']:02d}", r["metrics"]["area"],
                                      r["metrics"]["delay_ps"]) for r in valid]

    def final(r):
        if not (r.get("gates_passed") and r.get("metrics")):
            return "failed"
        A, D = r["metrics"]["area"], r["metrics"]["delay_ps"]
        ok = (D <= d0 * cfg["area_track_delay_limit"] if r["track"] == "area"
              else A <= a0 * cfg["delay_track_area_limit"])
        if not ok:
            return "constraint-violating"
        # Ties share a Pareto point, even if the search skipped a duplicate.
        if any(a <= A and d <= D and (a < A or d < D) for _, a, d in pts):
            return "dominated"
        return "accepted"

    rows = []
    for r in rs:
        r["final_classification"] = final(r)
        m = r.get("metrics") or {}
        eq = r.get("equivalence") or {}
        rows.append({
            "architecture": arch, "track": r["track"], "iteration": r["iteration"], "parent": r["parent"],
            "final_classification": r["final_classification"], "classification_at_eval": r["classification"],
            "reason": r["reason"], "syntax_retries": r["syntax_retries"], "compile": r["compile"],
            "regression": r.get("simulation"), "equivalence": eq.get("status", "not run"),
            "equivalence_pdf_template": (eq.get("pdf_original_template") or {}).get("status", "not run"),
            "arch_guard": (r.get("arch_guard") or {}).get("status", "not run"),
            "mapped_netlist_equiv": r.get("gl_equivalence", "not run"),
            "area_um2": m.get("area", ""), "delay_ps": m.get("delay_ps", ""), "cells": m.get("cell_count", ""),
            "A_norm": (r.get("normalized") or {}).get("area", ""), "D_norm": (r.get("normalized") or {}).get("delay", ""),
            "structure": structure(arch, ROOT / arch / f"{r['track']}_track" / f"iter_{r['iteration']:02d}" / "candidate.v"),
            "llm_hypothesis": r.get("llm_hypothesis", "").replace("\n", " ")[:300],
            "rtl_sha256": r["hashes"]["rtl"]})
    base_row = {"architecture": arch, "track": "baseline", "iteration": "", "parent": "",
                "final_classification": "baseline", "classification_at_eval": "baseline", "reason": "frozen Project 1 design",
                "syntax_retries": 0, "compile": "pass", "regression": "pass", "equivalence": "pass (self)",
                "equivalence_pdf_template": "pass (self)", "arch_guard": "pass", "mapped_netlist_equiv": "pass",
                "area_um2": a0, "delay_ps": d0, "cells": b["cell_count"], "A_norm": 1.0, "D_norm": 1.0,
                "structure": structure(arch, ROOT / arch / "baseline" / "adder16_baseline.v"),
                "llm_hypothesis": "", "rtl_sha256": F.sha256(ROOT / arch / "baseline" / "adder16_baseline.v")}
    rows = [base_row] + rows
    with (ROOT / arch / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(base_row))
        w.writeheader()
        w.writerows(rows)

    # best per track (valid, within its own constraint)
    best = {}
    for track, key in (("area", lambda r: (r["metrics"]["area"], r["metrics"]["delay_ps"])),
                       ("delay", lambda r: (r["metrics"]["delay_ps"], r["metrics"]["area"]))):
        c = [r for r in rs if r["track"] == track and r["final_classification"] in ("accepted", "dominated")]
        bt = min(c, key=key) if c else None
        improves = bt and ((track == "area" and bt["metrics"]["area"] < a0 - 1e-9) or
                           (track == "delay" and bt["metrics"]["delay_ps"] < d0 - 1e-9))
        best[track] = bt if improves else None
        dst = ROOT / arch / f"best_{track}.v"
        if best[track]:
            shutil.copy(ROOT / arch / f"{track}_track" / f"iter_{bt['iteration']:02d}" / "candidate.v", dst)
        else:
            dst.unlink(missing_ok=True)
    (ROOT / arch / "best.json").write_text(json.dumps({
        t: (None if v is None else {"iteration": v["iteration"], "area_um2": v["metrics"]["area"],
                                    "delay_ps": v["metrics"]["delay_ps"], "A_norm": v["normalized"]["area"],
                                    "D_norm": v["normalized"]["delay"], "file": f"best_{t}.v"})
        for t, v in best.items()}, indent=2))

    # plot
    fig, ax = plt.subplots(figsize=(7.6, 4.7))
    # draw order puts accepted points on top; identical metrics share one point and one merged label
    style = {"dominated": ("s", "tab:gray", 3), "constraint-violating": ("x", "tab:red", 4),
             "accepted": ("o", "tab:green", 5)}
    for cls, (mk, col, z) in style.items():
        pp = [r for r in rs if r["final_classification"] == cls]
        if pp:
            ax.scatter([r["normalized"]["area"] for r in pp], [r["normalized"]["delay"] for r in pp],
                       marker=mk, color=col, s=55, label=f"{cls} ({len(pp)})", zorder=z)
    groups = {}
    for r in rs:
        if r.get("normalized"):
            groups.setdefault((r["normalized"]["area"], r["normalized"]["delay"]), []).append(
                f"{r['track'][0].upper()}{r['iteration']}")
    ax.scatter([1], [1], marker="*", s=150, color="black", label="baseline", zorder=4)
    # Mark the winners of each search separately from the full frontier.
    winners = {f"{track[0].upper()}{r['iteration']}": track for track, r in best.items() if r}
    for (x, y), names in groups.items():
        label = "/".join(names)
        track = next((winners[n] for n in names if n in winners), None)
        if track:
            label += f" · best in {track} track"
        # Put the lower of two nearby points below its marker.
        below = any(abs(x - u) < 0.009 and 0 < v - y < 0.016 for u, v in groups)
        ax.annotate(label, (x, y), textcoords="offset points", xytext=(6, -10 if below else 5),
                    fontsize=8, color="#164c8a" if track else "#242c36", weight="bold" if track else "normal")
    ax.margins(x=0.14, y=0.12)
    # Keep the axes focused on measured points. Draw limits only when in view.
    dlim, alim = cfg["area_track_delay_limit"], cfg["delay_track_area_limit"]
    if ax.get_ylim()[0] < dlim < ax.get_ylim()[1]:
        ax.axhline(dlim, ls="--", lw=1, color="tab:orange")
    if ax.get_xlim()[0] < alim < ax.get_xlim()[1]:
        ax.axvline(alim, ls=":", lw=1, color="tab:purple")
    ax.set_xlabel("Normalized area")
    ax.set_ylabel("Normalized delay")
    ax.set_title(f"{arch}16   /   Baseline {a0:.3f} µm² and {d0:.2f} ps", loc="left", fontsize=12, weight="bold", pad=12)
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.5,-0.16), frameon=False)
    fig.text(0.5, 0.025, f"A = area track (delay ≤ {dlim:.2f}× baseline)      D = delay track (area ≤ {alim:.2f}× baseline)",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0,0.045,1,1))
    fig.savefig(ROOT / arch / "pareto.pdf")
    fig.savefig(ROOT / arch / "pareto.png", dpi=130)
    plt.close(fig)
    synth = sum(1 for r in rs if r.get("synthesis") and r["synthesis"].get("status") == "pass")
    counts = {c: sum(r["final_classification"] == c for r in rs) for c in
              ("accepted", "dominated", "constraint-violating", "failed")}
    print(f"{arch}: {len(rs)} proposals, {synth} reached synthesis, {counts}; "
          f"best area: {best['area'] and best['area']['iteration']}, best delay: {best['delay'] and best['delay']['iteration']}")


if __name__ == "__main__":
    cfg = F.load_config()
    for arch in F.ARCHS:
        summarize(arch, cfg)
