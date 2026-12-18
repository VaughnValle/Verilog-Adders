#!/usr/bin/env python3
"""Phase III/IV: process ONE candidate through the PDF's state machine.

    python3 common/run_candidate.py prepare  <ARCH> <area|delay> <ITER>
        -> writes <ARCH>/<track>_track/iter_NN/attempt_0/prompt.md (+ llm_input.md for the LLM)
    python3 common/run_candidate.py evaluate <ARCH> <area|delay> <ITER>
        -> reads the latest attempt's response.md, then: extract RTL -> compile -> full regression
           -> formal equivalence vs frozen baseline -> architecture guard -> synthesis -> parse
           -> classify -> result.json.  A compile failure gets a focused repair prompt (a new
           attempt, not a new proposal) up to config.max_syntax_retries.
    python3 common/run_candidate.py status   <ARCH> <area|delay> <ITER>

LLM: the course key expired; with instructor approval the LLM is a Claude subagent run through
Claude Code. It receives llm_input.md verbatim and writes its raw answer to response.md.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F

ROOT = F.ROOT
LLM_MODEL = "claude-opus-5-5 via Claude Code subagent (general-purpose); no sampling controls exposed"
LLM_NOTE = ("Course Portkey key expired at end of semester; instructor approved using the student's own "
            "LLM. Each prompt is passed verbatim to a fresh subagent instructed to use no tools except "
            "writing its answer to response.md.")

SYSTEM = ("You are an expert digital designer. You optimize structural, synthesizable Verilog adders for a "
          "Nangate45 standard-cell flow (Yosys + ABC). You propose exactly one explainable structural change "
          "at a time and never change the function.")

RULES = {
    "CSkipA": """Architecture-preserving track (carry-skip). REQUIRED to keep:
- ripple-carry blocks built from instances of a full-adder cell module (module name starting with `FA`);
- per block, a skip unit (module name containing `Skip`) that forms the block-propagate signal from the
  block's operand bits and selects the block's carry-in when the block fully propagates, else the ripple
  carry-out; at least 2 skip units in total.
ALLOWED: change block sizes (uniform or variable, e.g. 3-4-5-4 or 2-4-6-4), change the number of blocks,
drop the skip unit where it is provably useless (e.g. a block whose carry-in is the constant 0), share the
per-bit propagate signals between the ripple chain and the skip logic, rewrite cell equations with bitwise
operators, restructure the skip multiplexer, add parameterised or separately named block modules.""",
    "KSA": """Architecture-preserving track (Kogge-Stone family parallel prefix). REQUIRED to keep:
- bitwise generate/propagate pre-processing per bit;
- a parallel-prefix network of prefix-operator cells (module names containing `Circle`, `Prefix`,
  `Black` or `Gray`) computing every carry G[i:0]; at least 15 prefix-operator instances;
- XOR post-processing sum[i] = p[i] ^ carry-into-bit-i.
ALLOWED: replace cells whose group-propagate output is never used by generate-only ("gray") cells,
remove logic that cannot affect the outputs, change prefix-node placement or sparsity (e.g. sparse
Kogge-Stone, or a Han-Carlson-like arrangement), change how levels share nodes, change how the final
carries are taken, rewrite cell equations with bitwise operators. Not allowed: a ripple carry chain.""",
}

FORBIDDEN = """FORBIDDEN in every candidate: the arithmetic operators + - * on data signals (index arithmetic inside
part-selects is fine); `always`, `initial`, `reg`, clocks, registers, latches, pipelining, delays (#),
system tasks; any change to the top-module name, port names, directions or widths; an extra carry-in;
anything that changes the result {cout, sum} = a + b (unsigned 16-bit, no carry-in)."""

FORMAT = """Return exactly this format and nothing else:
HYPOTHESIS: <one or two sentences: the single structural change and why the metrics above suggest it
will help the active objective>
CHANGE SUMMARY: <what you changed relative to the parent RTL>
```verilog
<the complete Verilog file: every module, synthesizable Verilog-2005>
```"""


def tdir(arch, track):
    return ROOT / arch / f"{track}_track"


def idir(arch, track, it):
    return tdir(arch, track) / f"iter_{it:02d}"


def baseline_metrics(arch):
    return json.loads((ROOT / arch / "baseline" / "metrics.json").read_text())


def all_results(arch):
    out = []
    for track in ("area", "delay"):
        for f in sorted(tdir(arch, track).glob("iter_*/result.json")):
            out.append(json.loads(f.read_text()))
    return out


def valid(r):
    return r.get("gates_passed") and r.get("metrics")


def within(track, a_norm, d_norm, cfg):
    return d_norm <= cfg["area_track_delay_limit"] + 1e-9 if track == "area" \
        else a_norm <= cfg["delay_track_area_limit"] + 1e-9


def best_in_track(arch, track, cfg):
    cands = [r for r in all_results(arch) if r["track"] == track and valid(r)
             and within(track, r["normalized"]["area"], r["normalized"]["delay"], cfg)]
    key = (lambda r: (r["metrics"]["area"], r["metrics"]["delay_ps"])) if track == "area" \
        else (lambda r: (r["metrics"]["delay_ps"], r["metrics"]["area"]))
    return min(cands, key=key) if cands else None


def fmt_metrics(name, area, delay, cells, a0, d0):
    return (f"| {name} | {area:.3f} | {delay:.2f} | {cells} | {area / a0:.3f} | {delay / d0:.3f} |")


def critical_path(log: Path) -> str:
    t = log.read_text(errors="replace") if log.exists() else ""
    sp = re.findall(r"ABC: Start-point = (.*)", t)
    cells = re.findall(r"ABC: Path\s+\d+ --\s+\d+ : \d+\s+\d+\s+(\S+)", t)
    return (f"{len(cells) - 1} cell stages on the critical path ({' -> '.join(cells[1:])}); "
            f"{sp[-1].strip() if sp else ''}") if cells else "n/a"


# ------------------------------------------------------------------------------ prompt ---

def build_prompt(arch, track, it) -> tuple[str, dict]:
    cfg = F.load_config()
    b = baseline_metrics(arch)
    a0, d0 = b["A0_um2"], b["D0_ps"]
    best = best_in_track(arch, track, cfg)
    parent = best
    if parent:
        prtl = (idir(arch, track, parent["iteration"]) / "candidate.v").read_text()
        pm, pname = parent["metrics"], f"iter_{parent['iteration']:02d}"
        pmix = parent["metrics"]["cell_mix"]
        ppath = critical_path(ROOT / parent["synthesis"]["log"])
    else:
        prtl = (ROOT / arch / "baseline" / "adder16_baseline.v").read_text()
        pm = {"area": a0, "delay_ps": d0, "cell_count": b["cell_count"]}
        pname, pmix = "baseline", b["cell_mix"]
        ppath = critical_path(ROOT / arch / "baseline" / "synth_run1" / "synth" / "yosys.log")
    if track == "area":
        objective = (f"AREA track: minimise mapped area A, subject to the hard constraint "
                     f"D <= 1.10 * D0 = {1.10 * d0:.2f} ps.")
    else:
        objective = (f"DELAY track: minimise mapped delay D, subject to the hard constraint "
                     f"A <= 1.25 * A0 = {1.25 * a0:.3f} um^2.")
    rows = ["| design | area (um^2) | delay (ps) | cells | A/A0 | D/D0 |", "|---|---|---|---|---|---|",
            fmt_metrics("baseline", a0, d0, b["cell_count"], a0, d0)]
    rows.append(fmt_metrics(f"parent ({pname})", pm["area"], pm["delay_ps"], pm["cell_count"], a0, d0))
    if best:
        rows.append(fmt_metrics(f"best valid in this track (iter_{best['iteration']:02d})", best["metrics"]["area"],
                                best["metrics"]["delay_ps"], best["metrics"]["cell_count"], a0, d0))
    else:
        rows.append("| best valid in this track | (none yet: the baseline is the reference) | | | | |")
    hist = []
    for r in all_results(arch):
        if r["track"] != track:
            continue
        line = f"- iter_{r['iteration']:02d} (parent {r['parent']}): hypothesis: {r.get('llm_hypothesis', '')[:300]}\n  outcome: {r['classification']}"
        if valid(r):
            line += (f"; A = {r['metrics']['area']:.3f} ({r['normalized']['area']:.3f} x A0), "
                     f"D = {r['metrics']['delay_ps']:.2f} ps ({r['normalized']['delay']:.3f} x D0), "
                     f"cells = {r['metrics']['cell_count']}")
        line += f"; reason: {r['reason'][:400]}"
        hist.append(line)
    other = [r for r in all_results(arch) if r["track"] != track and valid(r)]
    other_txt = "\n".join(f"- {r['track']} track iter_{r['iteration']:02d}: A = {r['metrics']['area']:.3f}, "
                          f"D = {r['metrics']['delay_ps']:.2f} ps; {r.get('llm_hypothesis', '')[:160]}"
                          for r in other) or "- none yet"
    top = F.ARCHS[arch]
    user = f"""You are improving a verified 16-bit {arch} adder (top module `{top}`) using Yosys/ABC synthesis feedback.

## Active objective
{objective}

## Fixed interface and behaviour (must not change)
Exact top-level header:
`module {top}(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);`
Purely combinational: {{cout, sum}} = a + b as unsigned 16-bit operands, no carry-in, no clock, no state.

## Fixed measurement flow (identical for every design; you cannot change it)
Yosys 0.66: read_verilog; hierarchy; flatten; proc; opt; techmap; opt;
abc -liberty NangateOpenCellLibrary_typical.lib (Nangate45) -constr (driving cell BUF_X1, load 10 fF) -D {cfg['delay_ps']};
then stat -liberty. ABC re-synthesises the flattened logic as an AND-inverter graph (strash, dc2, &dch, &nf),
so purely cosmetic RTL changes (renaming, regrouping equivalent expressions) usually disappear; only real
changes to the logic structure survive. Area = sum of Liberty cell areas; delay = ABC `stime -p`.

## Metrics
{chr(10).join(rows)}

Parent mapped cell mix: {json.dumps(pmix)}
Parent critical path: {ppath}

## History of this track (most recent last)
{chr(10).join(hist) if hist else "- none: this is the first proposal of this track"}

## Valid designs from the other track (for context)
{other_txt}

## Rules
{RULES[arch]}

{FORBIDDEN}

Every candidate is rejected unless it compiles with iverilog -Wall, passes the fixed 1,000+-vector
regression, and is proven formally equivalent to the baseline by Yosys (equiv_simple, ports only).

## Parent RTL ({pname})
```verilog
{prtl.strip()}
```

## Task
Propose ONE structural change to the parent RTL that you expect to improve the active objective while
meeting the hard constraint. Base it on the metrics, the cell mix, the critical path and the history
(do not repeat a change that already failed or had no effect unless you explain what is different).

{FORMAT}"""
    meta = {"parent": pname, "parent_iteration": parent["iteration"] if parent else None}
    return user, meta


def repair_prompt(arch, prev_prompt_user, prev_rtl, diagnostic) -> str:
    top = F.ARCHS[arch]
    return f"""The Verilog you proposed for `{top}` failed to COMPILE with `iverilog -g2012 -Wall` together with the fixed
regression testbench. Make a focused repair of the compilation problem only, keeping your intended
structural change.

## Exact diagnostic
```
{diagnostic.strip()[:5000]}
```

## Your previous RTL
```verilog
{prev_rtl.strip()}
```

## The original request (for reference)
{prev_prompt_user}

{FORMAT}"""


def write_attempt(d: Path, user: str, attempt: int, kind: str):
    a = d / f"attempt_{attempt}"
    a.mkdir(parents=True, exist_ok=True)
    (a / "prompt.md").write_text(f"## system\n\n{SYSTEM}\n\n## user\n\n{user}\n")
    (a / "llm_input.md").write_text(
        "You are acting as a plain LLM completion endpoint for a hardware-design experiment.\n"
        "Rules: apart from reading this one file, do not read, search or run anything (no other files,\n"
        "no simulation, no synthesis). Answer from your own knowledge only. Use exactly one Write call.\n"
        f"Write your complete answer to the request below, exactly as you would reply, to the file\n"
        f"{(a / 'response.md').resolve()}\nThen reply with the single word DONE.\n\n"
        f"=== SYSTEM ===\n{SYSTEM}\n\n=== USER ===\n{user}\n")
    (a / "attempt.json").write_text(json.dumps({"attempt": attempt, "kind": kind,
                                                "prepared": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                "model": LLM_MODEL, "note": LLM_NOTE}, indent=2))
    return a


def cmd_prepare(arch, track, it):
    d = idir(arch, track, it)
    if (d / "result.json").exists():
        sys.exit(f"{d} already evaluated")
    user, meta = build_prompt(arch, track, it)
    d.mkdir(parents=True, exist_ok=True)
    (d / "iteration.json").write_text(json.dumps({"architecture": arch, "track": track, "iteration": it,
                                                  **meta, "started": time.strftime("%Y-%m-%dT%H:%M:%S")},
                                                 indent=2))
    a = write_attempt(d, user, 0, "proposal")
    print(f"NEEDS_RESPONSE {a / 'llm_input.md'}")


def latest_attempt(d: Path) -> Path:
    atts = sorted(d.glob("attempt_*"), key=lambda p: int(p.name.split("_")[1]))
    if not atts:
        sys.exit(f"no attempts in {d}; run prepare first")
    return atts[-1]


def extract(text: str):
    blocks = re.findall(r"```(?:verilog|systemverilog|v)?\s*\n(.*?)```", text, re.S)
    rtl = ("\n\n".join(b.strip() for b in blocks) + "\n") if blocks else ""
    hyp = re.search(r"HYPOTHESIS:\s*(.*?)(?:\n\s*CHANGE SUMMARY:|\n```|$)", text, re.S)
    chg = re.search(r"CHANGE SUMMARY:\s*(.*?)(?:\n```|$)", text, re.S)
    return rtl, (hyp.group(1).strip() if hyp else ""), (chg.group(1).strip() if chg else "")


def classify(arch, track, metrics, cfg):
    b = baseline_metrics(arch)
    an, dn = metrics["area"] / b["A0_um2"], metrics["delay_ps"] / b["D0_ps"]
    if not within(track, an, dn, cfg):
        lim = (f"D/D0 = {dn:.3f} > {cfg['area_track_delay_limit']}" if track == "area"
               else f"A/A0 = {an:.3f} > {cfg['delay_track_area_limit']}")
        return "constraint-violating", f"violates the {track}-track constraint: {lim}"
    pts = [("baseline", b["A0_um2"], b["D0_ps"])] + [
        (f"{r['track']} iter_{r['iteration']:02d}", r["metrics"]["area"], r["metrics"]["delay_ps"])
        for r in all_results(arch) if valid(r)]
    A, D = metrics["area"], metrics["delay_ps"]
    # weak dominance: an existing design that is no worse in both metrics means this one adds nothing
    dom = [n for n, a, d in pts if a <= A + 1e-9 and d <= D + 1e-9]
    if dom:
        return "dominated", (f"valid and within the constraint, but no better than {', '.join(dom)} "
                             f"in either area or delay")
    return "accepted", "passed every gate, meets the track constraint, not dominated by any valid design so far"


def cmd_evaluate(arch, track, it):
    cfg = F.load_config()
    d = idir(arch, track, it)
    a = latest_attempt(d)
    att = json.loads((a / "attempt.json").read_text())
    resp = a / "response.md"
    if not resp.exists() or not resp.read_text().strip():
        print(f"NEEDS_RESPONSE {a / 'llm_input.md'}")
        return
    rtl, hyp, chg = extract(resp.read_text())
    cand = a / "candidate.v"
    cand.write_text(rtl or "// no ```verilog block found in the response\n")
    att.update(responded=time.strftime("%Y-%m-%dT%H:%M:%S"), hypothesis=hyp, change_summary=chg,
               rtl_sha256=F.sha256(cand))
    reg = F.regression(arch, cand, a)
    att["regression"] = reg
    (a / "attempt.json").write_text(json.dumps(att, indent=2))
    n = int(a.name.split("_")[1])
    if reg["compile"] == "fail" and n < cfg["max_syntax_retries"]:
        user0 = (d / "attempt_0" / "prompt.md").read_text().split("## user\n\n", 1)[1]
        nxt = write_attempt(d, repair_prompt(arch, user0, rtl, reg["compile_output"]), n + 1, "syntax repair")
        print(f"COMPILE_FAILED -> repair prompt written. NEEDS_RESPONSE {nxt / 'llm_input.md'}")
        return

    meta = json.loads((d / "iteration.json").read_text())
    b = baseline_metrics(arch)
    res = {"architecture": arch, "track": track, "iteration": it, "parent": meta["parent"],
           "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "final_attempt": a.name,
           "attempts": n + 1, "syntax_retries": n, "llm": {"model": LLM_MODEL, "note": LLM_NOTE},
           "llm_hypothesis": hyp, "llm_change_summary": chg,
           "student_explanation": "TODO(student): explain the proposed structural change in your own words",
           "hashes": {"rtl": F.sha256(cand),
                      "baseline": F.sha256(ROOT / arch / "baseline" / "adder16_baseline.v"),
                      "synth_script_template": F.sha256(ROOT / cfg["synth_template"]),
                      "abc_constr": F.sha256(ROOT / cfg["abc_constr"]),
                      "liberty": cfg["liberty_sha256"]},
           "compile": reg["compile"], "compile_warnings": reg.get("compile_warnings", []),
           "simulation": reg.get("simulation"), "regression": {k: reg.get(k) for k in
                                                               ("vectors_passed", "vectors_total", "vectors_failed",
                                                                "first_mismatches", "compile_log", "sim_log")},
           "equivalence": None, "arch_guard": None, "synthesis": None, "metrics": None,
           "normalized": None, "gates_passed": False}
    (d / "candidate.v").write_text(cand.read_text())

    def finish(cls, reason):
        res["classification"], res["reason"] = cls, reason
        (d / "result.json").write_text(json.dumps(res, indent=2))
        print(f"DONE {arch} {track} iter_{it:02d}: {cls} - {reason}")

    if reg["compile"] == "fail":
        return finish("failed", f"compile failed after {n} syntax repair(s): {reg['compile_output'][:300]}")
    if reg["compile_warnings"]:
        return finish("failed", f"serious compile warnings: {reg['compile_warnings'][:3]}")
    if reg["simulation"] != "pass":
        return finish("failed", f"regression failed: {reg.get('vectors_failed')} of {reg.get('vectors_total')} "
                                f"vectors wrong; first: {(reg.get('first_mismatches') or ['?'])[0]}")
    eq = F.equivalence(arch, cand, a)
    res["equivalence"] = eq
    if eq["status"] != "pass":
        return finish("failed", f"formal equivalence failed: {eq['unproven']} unproven $equiv cells "
                                f"{eq['unproven_examples'][:3]}")
    g = F.arch_guard(arch, cand)
    res["arch_guard"] = g
    if g["status"] != "pass":
        return finish("failed", f"architecture guard (preserving track): {'; '.join(g['problems'])}")
    s = F.synthesize(arch, cand, a)
    res["synthesis"] = {k: v for k, v in s.items() if k != "metrics"}
    if s["status"] != "pass":
        return finish("failed", f"synthesis failed: {s.get('reason')}")
    m = s["metrics"]
    res["metrics"] = {"area": m["area"]["value"], "area_unit": m["area"]["unit"], "area_raw": m["area"]["raw"],
                      "delay_ps": m["delay"]["value"], "delay_raw": m["delay"]["raw"],
                      "cell_count": m["cell_count"]["value"], "cell_mix": m["cell_mix"]}
    res["normalized"] = {"area": round(m["area"]["value"] / b["A0_um2"], 4),
                         "delay": round(m["delay"]["value"] / b["D0_ps"], 4)}
    res["gl_equivalence"] = F.gl_equivalence(arch, cand, a / "synth" / "mapped.v", a)["status"]
    res["gates_passed"] = True
    cls, why = classify(arch, track, res["metrics"], cfg)
    finish(cls, why)


def cmd_status(arch, track, it):
    d = idir(arch, track, it)
    if (d / "result.json").exists():
        r = json.loads((d / "result.json").read_text())
        print(f"DONE {r['classification']}: {r['reason']}")
    elif d.exists():
        a = latest_attempt(d)
        print(("AWAITING_EVALUATE " if (a / "response.md").exists() else "NEEDS_RESPONSE ") + str(a / "llm_input.md"))
    else:
        print("NOT_STARTED")


if __name__ == "__main__":
    cmd, arch, track, it = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    assert arch in F.ARCHS and track in ("area", "delay")
    {"prepare": cmd_prepare, "evaluate": cmd_evaluate, "status": cmd_status}[cmd](arch, track, it)
