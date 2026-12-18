#!/usr/bin/env python3
"""Generate the Project 2 report skeleton (report.md) with every table filled from the raw records.
Analysis paragraphs are left as ✍️ prompts for the student. Refuses to overwrite an edited report.

    python3 common/make_report.py [--force]
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F

ROOT = F.ROOT
OUT = ROOT / "report.md"
if OUT.exists() and "--force" not in sys.argv:
    sys.exit("report.md exists (it may contain your edits); use --force to regenerate")
cfg = F.load_config()


def rows(arch):
    return list(csv.DictReader((ROOT / arch / "summary.csv").open()))


def iter_table(arch):
    h = ("| Track | Iter | Parent | Final class | Area (um^2) | Delay (ps) | Cells | A/A0 | D/D0 | Measured structure |\n"
         "|---|---|---|---|---|---|---|---|---|---|\n")
    out = []
    for r in rows(arch):
        out.append(f"| {r['track']} | {r['iteration']} | {r['parent']} | {r['final_classification']} | {r['area_um2']} | "
                   f"{r['delay_ps']} | {r['cells']} | {r['A_norm']} | {r['D_norm']} | {r['structure']} |")
    return h + "\n".join(out)


def baseline_table():
    out = ["| Architecture | Top | A0 (um^2) | D0 (ps) | Cells | Cell mix |", "|---|---|---|---|---|---|"]
    for a in F.ARCHS:
        b = json.loads((ROOT / a / "baseline" / "metrics.json").read_text())
        mix = ", ".join(f"{k}×{v}" for k, v in b["cell_mix"].items())
        out.append(f"| {a} | `{b['top']}` | {b['A0_um2']} | {b['D0_ps']} | {b['cell_count']} | {mix} |")
    return "\n".join(out)


def best_table():
    out = ["| Architecture | Track | Iter | Area (um^2) | Delay (ps) | A/A0 | D/D0 | RTL |", "|---|---|---|---|---|---|---|---|"]
    for a in F.ARCHS:
        best = json.loads((ROOT / a / "best.json").read_text())
        for t, v in best.items():
            if v:
                out.append(f"| {a} | {t} | {v['iteration']} | {v['area_um2']} | {v['delay_ps']} | {v['A_norm']} | "
                           f"{v['D_norm']} | `{a}/{v['file']}` |")
            else:
                out.append(f"| {a} | {t} | — | no candidate improved this track | | | | |")
    return "\n".join(out)


def counts(arch):
    rs = rows(arch)[1:]
    c = {}
    for r in rs:
        c[r["final_classification"]] = c.get(r["final_classification"], 0) + 1
    return f"{len(rs)} proposals, all reached synthesis: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items()))


ARCH_Q = """> ✍️ Answer for this architecture (PDF Phase VI):
> - Largest valid **area** reduction — which RTL change, and why did the mapped cell mix change?
> - Largest valid **delay** reduction — what happened to area and fanout?
> - Which proposals failed simulation or equivalence? (None did — say what the unsuccessful ones did instead.)
> - Which source-level changes disappeared after synthesis? (Look for identical metrics.)
> - Did the loop converge, oscillate, or rediscover similar structures?
> - How does the final frontier relate to the starting architecture and its expected carry path?"""

md = f"""# Project 2 Report — Yosys-guided optimization of CSkipA16 and KSA16

This template draws its tables from the experiment records. Section 4 describes how an LLM
proposed candidate RTL. Document any additional assistance when completing the analysis.

## 1. Starting architectures and Project 1 status

Both baselines are the frozen Project 1 designs (read-only copies in `<arch>/baseline/adder16_baseline.v`):
CSkipA16 (4-bit blocks, ripple FA chains + skip units) and KSA16 (radix-2 Kogge–Stone, 49 prefix cells,
depth 4). Project 1 evidence is copied into `<arch>/baseline/project1_evidence/` (final self-checking TB
pass, 1000/1000 random stress, bug-detection results). In Project 2 each baseline was re-verified:
compile with `-Wall` (0 warnings), the frozen regression (CSkipA 1043/1043, KSA 1044/1044 vectors),
self-equivalence, and the architecture guard (`<arch>/baseline/verification/`).

## 2. Fixed experiment contract

See `environment.md` (generated) for versions, the Liberty SHA-256, units and both documented template
additions. Summary: Yosys 0.66 + ABC, Icarus Verilog 13.0, Nangate45 `NangateOpenCellLibrary_typical.lib`,
`set_driving_cell BUF_X1` / `set_load 10.0`, delay target `-D {cfg['delay_ps']}` ps (fixed from a calibration run before any
candidate; not binding — identical netlists with and without it), area track D ≤ 1.10·D0, delay track A ≤ 1.25·A0.

## 3. Baselines

{baseline_table()}

Both baselines synthesize identically twice, and each mapped netlist is proven equivalent to its RTL with
the Liberty cell functions. Reviewer note: the CSkipA baseline's ABC critical path is a 16-stage
AOI21/OAI21 ripple from `b[1]` to `sum[15]`: ABC's SAT sweeping merges each skip-mux output with the
logically identical ripple carry-out, so the skip path does not survive mapping. KSA's 4-level tree is
re-synthesised by ABC into a 10-cell chain of complex gates (AOI221/OAI221/NOR3), which is why the
"faster" architecture maps slower (526.7 ps vs 444.9 ps).

> ✍️ Explain in your own words why the KSA baseline maps slower than CSkipA under this flow.

## 4. Optimization algorithm

- **State machine** (`common/run_candidate.py`): prompt → LLM response → extract RTL → compile
  (`iverilog -g2012 -Wall`, frozen TB) → full regression → port-level formal equivalence vs baseline →
  architecture guard → synthesis → fail-closed parsing → classify → `result.json`. Extra: the mapped
  netlist is proven equal to the candidate RTL.
- **Prompt content**: exact interface and behaviour, active objective and hard constraint (with numbers),
  baseline/parent/best metrics, parent cell mix and ABC critical path, the full track history
  (hypothesis, outcome, metrics, reason), the other track's valid designs, allowed/forbidden
  transformations, the gates, and the parent RTL. One structural hypothesis per proposal.
- **Parent selection**: best valid design of the track within its constraint, else the baseline.
- **Retry policy**: compile errors get up to {cfg['max_syntax_retries']} focused repair attempts (not counted as proposals);
  regression/equivalence failures end the iteration and appear in the next prompt's history.
- **Stopping rule**: 5 proposals per track (10 per architecture; the requirement is ≥ 6 synthesized).
- **LLM**: Claude (`claude-opus-5-5`) as a Claude Code subagent, because the course key expired
  (instructor-approved). Each subagent read only its `llm_input.md` and wrote `response.md`.

## 5. Results — CSkipA16

{counts('CSkipA')}.

{iter_table('CSkipA')}

![CSkipA Pareto plot](CSkipA/pareto.png)

{ARCH_Q}

## 6. Results — KSA16

{counts('KSA')}.

{iter_table('KSA')}

![KSA Pareto plot](KSA/pareto.png)

Reviewer note (measured with `common/prefix_depth.py`): the **delay track stayed Kogge–Stone** for
iterations 0–2 (49 cells, depth 4) and then moved to **higher-valency** prefix cells (iter 3: 41 cells,
depth 3; iter 4: 35 cells, depth 3). The **area track left Kogge–Stone**: iter 0 is a Han–Carlson tree
(32 cells, depth 5) and later iterations approach a Brent–Kung-like tree (24 cells, depth 7). All remain
parallel-prefix adders (the chosen architecture-preserving interpretation), but they are not dense
Kogge–Stone and must be labelled as such.

{ARCH_Q}

> ✍️ Decide and state whether the Han–Carlson / Brent–Kung-like area designs count as
> "architecture-preserving" for your report (your Project 1 spec excluded those trees).

## 7. Best designs

{best_table()}

Reviewer notes:
- **CSkipA best delay (delay iter 4)** — 5 variable blocks 2-3-4-4-3; block 0 ripple-only; each skipped
  block's carry-out is computed by a separate carry-in-independent ripple (`RCAGen`), so the skip mux
  selects between the incoming carry and a block generate. It is also the smallest CSkipA design overall
  (0.981·A0), smaller than the area track's best (area iter 0, 0.988·A0).
- **CSkipA best area (area iter 0)** — removes block 0's skip unit (its carry-in is the constant 0).
- **KSA best delay (delay iter 4)** — valency-3/4 first level on generate/transmit (`t = a | b`) leaves,
  35 prefix cells, depth 3.
- **KSA best area (area iter 4)** — Brent–Kung-like sparse tree, 24 prefix cells, depth 7. Delay iter 3
  is slightly smaller (0.9956·A0) but belongs to the delay track.

> ✍️ Write the student-authored architecture explanation of all four best designs (PDF §11 requires it).

## 8. Successful and unsuccessful proposals (≥ 2 each)

No proposal failed compilation, regression or formal equivalence. Unsuccessful proposals were
constraint-violating, dominated, or synthesis-neutral:

- **CSkipA area iter 3** (constraint-violating, D/D0 = 1.117): FA carry rewritten as `(p & cin) | (~p & a)`.
- **CSkipA area iter 4** (dominated, worse in both): propagate-select FA used only in blocks 2–3.
- **Synthesis-neutral**: CSkipA area iters 1 and 2 map to exactly the netlist of iter 0; CSkipA delay
  iter 2 equals iter 1; KSA area iter 3 equals iter 1.
- **KSA delay iter 1** (dominated): Ling-style pseudo-carry prefix network.

> ✍️ Detailed analysis of at least two successful (e.g. CSkipA delay iter 0/4, KSA delay iter 0/4) and two
> unsuccessful proposals: the hypothesis, what the netlist/critical path showed, and why.

## 9. Equivalence-script note

The PDF's original equivalence template rejects several valid candidates because `equiv_make` pairs
internal nets by name; every one of them passes the port-level proof, the full regression, and the
RTL-vs-netlist proof (table in `environment.md`). Acceptance used the port-level script; both results
are stored in every `result.json`.

## 10. Comparing the two architectures

> ✍️ Did the two baselines respond differently to the same strategies (e.g. removing constant-carry-in
> logic; computing block/group generate independently of carry-in)? Do not claim one architecture is
> universally better from one library, width and constraint setting.

## 11. Limitations

- One library corner, one width (16 bits), one ABC script and `-D` setting; ABC `stime` delay is an
  estimate, not signoff timing; no power analysis.
- Search budget: 5 proposals per track; LLM sampling not controllable (raw responses saved).
- Library copy from OpenROAD-flow-scripts; byte-identical to the course archive's Liberty file
  (same SHA-256). `common/resynth_all.py` would re-run everything for a different copy.
- Architecture guard is heuristic; topology labels come from measured prefix cell counts/depth.

> ✍️ Lessons learned (3–5 bullets in your own words).

## 12. Reproduction

```bash
cd HW/Project2
python3 common/baseline.py freeze && python3 common/baseline.py verify
python3 common/baseline.py calibrate && python3 common/baseline.py measure
python3 common/step.py <CSkipA|KSA> <area|delay>     # prepare / evaluate one proposal at a time
python3 common/plot_pareto.py && python3 common/environment.py
python3 common/explain.py --missing                  # per-candidate student explanations still to write
```
Every candidate directory stores the exact Yosys, equivalence and simulation command lines in its logs.
"""
OUT.write_text(md)
print(f"wrote {OUT}")
