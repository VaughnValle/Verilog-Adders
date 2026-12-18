#!/usr/bin/env python3
"""Write Project2/environment.md: versions, checksums, units, constraints, and documented deviations.
    python3 common/environment.py
"""
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F

ROOT = F.ROOT


def first_line(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return (p.stdout + p.stderr).strip().splitlines()[0]


def equiv_evidence() -> str:
    """Table of candidates where the PDF's original equivalence template disagrees with the gate."""
    import re
    rows = []
    for f in sorted(ROOT.glob("*/*_track/iter_*/result.json")):
        r = json.loads(f.read_text())
        e = r.get("equivalence") or {}
        o = e.get("pdf_original_template") or {}
        if o.get("status") != "fail":
            continue
        un = re.findall(r"Unproven \$equiv \S+: (\S+) (\S+)", (ROOT / o["log"]).read_text(errors="replace"))
        outs = sum(1 for a, _ in un if re.fullmatch(r"\\(sum|cout)_gold", a))
        reg = r.get("regression") or {}
        rows.append(f"| {r['architecture']} {r['track']} iter_{r['iteration']:02d} | {len(un)} ({outs} on output bits) "
                    f"| {e.get('status')} | {reg.get('vectors_passed')}/{reg.get('vectors_total')} "
                    f"| {r.get('gl_equivalence', 'n/a')} |")
    if not rows:
        return "\nNo candidate in this series produced a disagreement between the two equivalence scripts.\n"
    return ("\nCandidates that the PDF's original template rejects (all of them pass every other check):\n\n"
            "| Candidate | Unproven cells, PDF template | Port-level proof | Regression | RTL == mapped netlist |\n"
            "|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n"
            "The output-bit failures come from `equiv_make` aliasing: it pairs each output bus through the\n"
            "names of the internal wires that drive it (e.g. baseline `rca0.fa0.sum`, `skip0.p0` vs candidate\n"
            "`rca4.g_bit[2].fa.sum`). When block sizes change, these name lists no longer line up bit for bit,\n"
            "so equal outputs are reported as unproven (see `equiv/equiv_pdf_original.log`, 'Presumably\n"
            "equivalent wires'). The port-level script proves every output from the primary inputs alone.\n")


def main():
    cfg = F.load_config()
    lib = ROOT / cfg["liberty"]
    cal = cfg.get("delay_ps_calibration", {})
    base = {a: json.loads((ROOT / a / "baseline" / "metrics.json").read_text()) for a in F.ARCHS}
    md = f"""# Experiment environment — Project 2, series {cfg['series']}

Every baseline and candidate in this series uses exactly the configuration below
(`common/config.json`). Changing any of it starts a new series and requires re-running the baselines.

## Tools

| Item | Value |
|---|---|
| Yosys | `{first_line(['yosys', '-V'])}` |
| ABC (replay machine) | `{subprocess.check_output(['abc', '-c', 'version'], text=True).strip().splitlines()[-1] if shutil.which('abc') else 'See Yosys installation'}` |
| Icarus Verilog | `{first_line(['iverilog', '-V'])}` |
| Python | `{platform.python_version()}` |
| OS | `{platform.platform()}` |
| LLM | Claude (`claude-opus-5-5`) run as a Claude Code subagent — see "LLM" below |

## Liberty library

| Item | Value |
|---|---|
| File | `{cfg['liberty']}` (excluded from Git) |
| SHA-256 | `{F.sha256(lib)}` |
| Source | {cfg['liberty_source']} |
| Units | time `1ns` in the file; ABC reports delay in **ps**; capacitance **fF**; area **um^2** (sum of cell areas) |

The local OpenROAD-flow-scripts copy matches the frozen S1 hash. The course archive
`NangateOpenCellLibrary_typical.zip` was unavailable for comparison. Compare the SHA-256 of its
extracted Liberty file with this value. A different library requires a separate experiment series
with fresh measurements of both baselines and all candidates.

## ABC settings

`common/abc.constr` (identical for every design):
```
{(ROOT / cfg['abc_constr']).read_text().strip()}
```
Delay target `-D {cfg['delay_ps']}` ps. Rule fixed before any candidate was generated: 50% of the faster
baseline's natural delay (calibration run without `-D`), rounded to 10 ps.
Calibration natural delays: {json.dumps(cal.get('natural_delay_ps'))}.
Observation: with `-D {cfg['delay_ps']}` both baselines map to exactly the same netlist as without a target
(the target is unreachable, so ABC's `&nf/upsize/dnsize -D` steps change nothing). The setting is still frozen.

## Baselines (Phase I)

| Architecture | Top | A0 (um^2) | D0 (ps) | Cells | Two runs identical | Mapped netlist == RTL |
|---|---|---|---|---|---|---|
""" + "".join(f"| {a} | `{b['top']}` | {b['A0_um2']} | {b['D0_ps']} | {b['cell_count']} | {b['deterministic_two_runs']} | {b['mapped_netlist_equivalence']} |\n"
              for a, b in base.items()) + f"""
## Synthesis script — one documented addition to the PDF template

`common/synth_template.ys` = the PDF Phase II template plus a first line `read_liberty -lib @LIB@`.
Reason: without it, Yosys does not know the pin directions of the mapped Nangate cells, and `check`
reports every output bit as "used but has no driver" (16 `sum` bits + `cout` on the unmodified baseline),
which the PDF requires treating as a synthesis failure. With the line, the same baseline reports no
undriven outputs and identical area/delay (the cells were always connected: the mapped netlist is proven
equivalent to the RTL with the Liberty cell functions, see `common/gl_equiv_template.ys`).
The unmodified PDF template is kept as `common/synth_template_pdf_original.ys`.

## Equivalence script — one documented addition to the PDF template

`common/equiv_template.ys` = the PDF Phase IV template plus `rename -hide w:* x:* %d` before
`equiv_make`, so only the **ports** (the functional contract) are paired. Reason: `equiv_make` also pairs
internal nets that merely share a name. Test (kept in the project notes): a candidate whose outputs are
identical to the baseline but whose internal `skipN.P0Cout` differs fails the PDF template (3 unproven
cells) and passes the port-level script, while a real bug (dropped block-propagate term) fails both.
Both scripts run on every candidate; `result.json` records both results, and acceptance uses the
port-level one (zero unproven `$equiv` cells and exit code 0, as the PDF requires).

""" + equiv_evidence() + f"""
## Correctness gates (in order; any failure stops the candidate before synthesis)

1. compile: `iverilog -g2012 -Wall` with the frozen `<arch>/baseline/regression_tb.v` (benign
   `timescale` notes only);
2. regression: all {sum(json.loads((ROOT / a / 'baseline' / 'baseline_info.json').read_text())['regression_vectors'] for a in F.ARCHS)//2}+
   vectors per architecture (Project 1 smoke + coverage-refined + 1000 random, seed 2026), zero mismatches,
   no X/Z outputs;
3. formal equivalence vs the frozen baseline (port-level script above);
4. structural screen (`flowlib.arch_guard`) for ports, arithmetic shortcuts, state and delays.
   CSkipA needs full-adder instances and at least two skip units. KSA needs at least 15
   prefix-related instances by name, including carry taps. See report section 6 for the separate
   topology review.
5. synthesis + fail-closed parsing (`common/parse_reports.py`).

## LLM

The course Portkey key expired at the end of the semester; the instructor approved using the student's
own LLM. Each prompt (`attempt_N/prompt.md`) is wrapped in `attempt_N/llm_input.md` and given to a fresh
Claude Code subagent (model `claude-opus-5-5`, no sampling controls exposed) that is instructed to read only
that file, use no other tools, and write its raw answer to `attempt_N/response.md`. Outputs are therefore
not bit-reproducible; every raw response is preserved instead.

## Track constraints

Area track: minimise A subject to D <= {cfg['area_track_delay_limit']} * D0.
Delay track: minimise D subject to A <= {cfg['delay_track_area_limit']} * A0.
Syntax-only retries per proposal: {cfg['max_syntax_retries']} (not counted as proposals).
"""
    (ROOT / "environment.md").write_text(md)
    print("wrote environment.md")


if __name__ == "__main__":
    main()
