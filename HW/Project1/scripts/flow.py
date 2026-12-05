#!/usr/bin/env python3
"""Project 1 flow driver. Run from HW/Project1:

    python3 scripts/flow.py versions                  # record tool versions
    python3 scripts/flow.py smoke-tb   <ARCH_DIR>     # write the FIXED smoke testbench
    python3 scripts/flow.py rtl        <ARCH_DIR>     # Phase III  generate -> compile -> smoke -> repair
    python3 scripts/flow.py audit      <ARCH_DIR>     # Phase III  automated architecture audit
    python3 scripts/flow.py patterns   <ARCH_DIR>     # Phase IV   LLM initial patterns (no coverage feedback)
    python3 scripts/flow.py cov        <ARCH_DIR> --iter N [--patterns F]   # Phase V  measure coverage
    python3 scripts/flow.py refine     <ARCH_DIR> --iter N   # Phase V  LLM targeted patterns, then cov
    python3 scripts/flow.py golden     <ARCH_DIR>     # Phase VI   golden labels + final self-checking TB
    python3 scripts/flow.py stress     <ARCH_DIR> [--n 1000 --seed 2026]
    python3 scripts/flow.py bug        <ARCH_DIR> --buggy bug_experiment/buggy_adder16.v

Rules the flow enforces (from the assignment's core principles):
  * RTL repair keeps the smoke testbench FIXED.
  * Coverage refinement keeps the RTL FIXED (always final_adder16.v).
  * Every prompt, response, RTL attempt and log is kept.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # for golden_model.py

import audit as audit_mod
import structure_check
import covparse
import funccov
import llm
import tbgen
from common import (PROJECT, Arch, extract_json, extract_verilog, load_arch, load_patterns, run,
                    save_patterns)
from golden_model import golden

SYSTEM_RTL = ("You are an expert digital design engineer. You write synthesizable, structural "
              "Verilog-2005 that follows a natural-language hardware specification exactly.")
SYSTEM_TEST = ("You are a hardware verification engineer generating test stimulus for "
               "combinational adders. You never compute expected outputs; a separate golden model does.")


def interface_rules(arch: Arch) -> str:
    w = arch.width
    return f"""Interface constraints imposed by the verification environment (must hold exactly):
- Top-level module name: {arch.top}
- The testbench connects ports BY NAME and only these: output [{w-1}:0] sum, output cout, input [{w-1}:0] a, input [{w-1}:0] b
- Purely combinational: no clocks, no state, no `initial` blocks, no `always` blocks, no system tasks.
- Do NOT use the arithmetic operators + - * on data signals anywhere (index arithmetic inside
  generate-for loops or part selects is fine). The adder must be built from the structure in the specification.
- Put every module in one file."""


OUTPUT_FORMAT = """Respond in exactly this format:
CHANGE SUMMARY: <one or two sentences describing what you produced or changed and why>
```verilog
<the complete Verilog file>
```"""


def spec_text(arch: Arch) -> str:
    p = arch.dir / "adder16_spec.md"
    if not p.exists():
        sys.exit(f"{p} missing: write and commit the specification first (Phase II).")
    return p.read_text()


# --------------------------------------------------------------- Phase III ---

def cmd_smoke_tb(arch: Arch, _):
    out = arch.dir / "smoke_verification" / "adder16_tb_smoke.v"
    if out.exists():
        print(f"{out} already exists; it is FIXED for the repair loop, not overwriting.")
        return
    tbgen.write(out, tbgen.smoke_tb(arch))
    print("wrote", out)


def compile_and_smoke(arch: Arch, rtl: Path, n: int, out: Path | None = None) -> dict:
    """Compile + run the FIXED smoke TB. `out` = where logs go (arch dir, or an experiment dir)."""
    d = arch.dir
    out = out or d
    tag = "" if out == d else out.name + "_"
    smoke = d / "smoke_verification" / "adder16_tb_smoke.v"
    vvp = d / "build" / f"adder16_smoke_{tag}iter{n}.vvp"
    vvp.parent.mkdir(exist_ok=True)
    clog = out / "logs" / f"compile_iter{n}.log"
    clog.unlink(missing_ok=True)
    c = run(["iverilog", "-g2012", "-Wall", "-s", "adder16_tb_smoke", "-o", str(vvp.relative_to(d)),
             str(rtl.relative_to(d)), str(smoke.relative_to(d))], clog, d)
    res = {"compile": "pass" if c.returncode == 0 else "fail", "compile_log": str(clog.relative_to(d)),
           "compile_output": (c.stdout + c.stderr).strip()}
    if c.returncode:
        res["smoke"] = "not run"
        return res
    slog = out / "logs" / f"smoke_iter{n}.log"
    slog.unlink(missing_ok=True)
    s = run(["vvp", str(vvp.relative_to(d))], slog, d)
    ok = "SMOKE PASS" in s.stdout and "SMOKE FAIL" not in s.stdout
    res.update({"smoke": "pass" if ok else "fail", "smoke_log": str(slog.relative_to(d)),
                "smoke_output": s.stdout.strip()})
    sdir = d / "smoke_verification" if out == d else out / "smoke_verification"
    sdir.mkdir(exist_ok=True)
    shutil.copy(slog, sdir / f"smoke_output_iter{n}.log")
    return res


def audit_rtl(arch: Arch, rtl: Path, out: Path, n: int) -> list[str]:
    """Forbidden-construct audit + spec-conformance check. Returns hard failures (fed to repair)."""
    report, hard = audit_mod.audit(arch, rtl)
    (out / "logs" / f"audit_iter{n}.md").write_text(report)
    conf, counts = structure_check.check(arch.name, rtl)
    (out / "logs" / f"conformance_iter{n}.log").write_text(
        f"instances: {counts}\n" + ("PASSED\n" if not conf else "\n".join(conf) + "\n"))
    if conf:
        shown = conf[:40]
        if len(conf) > 40:
            shown.append(f"... and {len(conf) - 40} more deviations of the same kinds")
        hard = hard + [f"SPEC CONFORMANCE: {e}" for e in shown]
    return hard


def cmd_rtl(arch: Arch, args):
    d = arch.dir
    # --spec/--tag run a separate, labelled experiment (e.g. a prose-only spec) under
    # experiments/<tag>/ and never touch final_adder16.v or the main trajectory.
    spec = (d / args.spec).read_text() if args.spec else spec_text(arch)
    out = d / "experiments" / args.tag if args.tag else d
    for sub in ("prompts", "rtl_iterations", "logs"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    smoke = d / "smoke_verification" / "adder16_tb_smoke.v"
    if not smoke.exists():
        sys.exit("Run `smoke-tb` first: the smoke testbench must exist (and stay fixed) before generation.")
    traj_f = out / "logs" / "rtl_trajectory.json"
    traj = json.loads(traj_f.read_text()) if traj_f.exists() else []
    n = args.start if args.start is not None else len(traj)
    prev = None
    if n > 0:
        prev = traj[n - 1]
        if args.reaudit:
            # Re-check the saved attempt with the current audit (e.g. after adding the
            # spec-conformance check) and record that this happened.
            hard = audit_rtl(arch, d / prev["rtl"], out, prev["iter"])
            prev["audit_hard"] = hard
            prev["status"] = "PASS" if prev["compile"] == "pass" and prev["smoke"] == "pass" and not hard else "FAIL"
            prev["reaudit_note"] = "re-audited with scripts/structure_check.py (spec-conformance) before continuing"
            traj = [t if t["iter"] != prev["iter"] else prev for t in traj]
            traj_f.write_text(json.dumps(traj, indent=2))
            print(f"re-audit of iter {prev['iter']}: {len(hard)} hard finding(s) -> {prev['status']}")
            if prev["status"] == "PASS":
                return
    while n < args.max_iter:
        if prev is None:
            user = (f"Generate synthesizable Verilog RTL implementing this specification exactly.\n\n"
                    f"=== SPECIFICATION (adder16_spec.md) ===\n{spec}\n=== END SPECIFICATION ===\n\n"
                    f"{interface_rules(arch)}\n\n{OUTPUT_FORMAT}")
        else:
            prev_rtl = (d / prev["rtl"]).read_text()
            if prev["compile"] == "fail":
                kind, evidence = "COMPILATION (Icarus Verilog, iverilog -g2012 -Wall)", prev["compile_output"]
            elif prev.get("audit_hard"):
                kind, evidence = ("ARCHITECTURE AUDIT (forbidden constructs and conformance to the specification)",
                                  "\n".join(prev["audit_hard"]))
            else:
                kind, evidence = ("SMOKE SIMULATION (fixed testbench; expected values = a + b)",
                                  prev.get("smoke_output", ""))
            user = (f"The Verilog below was generated from the specification but failed {kind}.\n\n"
                    f"=== SPECIFICATION (adder16_spec.md) ===\n{spec}\n=== END SPECIFICATION ===\n\n"
                    f"=== CURRENT RTL ({Path(prev['rtl']).name}) ===\n```verilog\n{prev_rtl}```\n\n"
                    f"=== EXACT DIAGNOSTIC ===\n```\n{evidence[:6000]}\n```\n\n"
                    "Make a focused repair: change only what is needed to fix this diagnostic while "
                    "preserving the specified architecture. The testbench is fixed and must not be "
                    f"worked around.\n\n{interface_rules(arch)}\n\n{OUTPUT_FORMAT}")
        msgs = [{"role": "system", "content": SYSTEM_RTL}, {"role": "user", "content": user}]
        reply = llm.chat(msgs, out / "prompts" / f"rtl_iter_{n}")
        rtl = out / "rtl_iterations" / f"rtl_iter_{n}.v"
        rtl.write_text(extract_verilog(reply))
        m = re.search(r"CHANGE SUMMARY:\s*(.*)", reply)
        rec = {"iter": n, "rtl": str(rtl.relative_to(d)),
               "prompt": str((out / "prompts" / f"rtl_iter_{n}_prompt.md").relative_to(d)),
               "response": str((out / "prompts" / f"rtl_iter_{n}_response.md").relative_to(d)),
               "change_summary": m.group(1).strip() if m else "", "repairing": prev["iter"] if prev else None}
        rec.update(compile_and_smoke(arch, rtl, n, out))
        hard = audit_rtl(arch, rtl, out, n) if rec["compile"] == "pass" else []
        rec["audit_hard"] = hard
        rec["status"] = ("PASS" if rec["compile"] == "pass" and rec["smoke"] == "pass" and not hard
                         else "FAIL")
        traj = [t for t in traj if t["iter"] != n] + [rec]
        traj_f.write_text(json.dumps(traj, indent=2))
        print(f"iter {n}: compile={rec['compile']} smoke={rec['smoke']} audit_hard={len(hard)} -> {rec['status']}")
        if rec["status"] == "PASS":
            target = d / "final_adder16.v" if out == d else out / "accepted_rtl.v"
            shutil.copy(rtl, target)
            print(f"accepted rtl_iter_{n}.v -> {target.relative_to(d)}  (now do the manual architecture audit)")
            return
        prev, n = rec, n + 1
    print("max iterations reached without a passing design; inspect logs/ and consider a spec revision.")


def cmd_audit(arch: Arch, args):
    rtl = arch.dir / (args.rtl or "final_adder16.v")
    report, hard = audit_mod.audit(arch, rtl)
    out = arch.dir / "logs" / "architecture_audit_auto.md"
    out.write_text(report)
    print(report)
    print("wrote", out)


# ---------------------------------------------------------------- Phase IV ---

def _ask_patterns(arch: Arch, user: str, prefix: Path) -> dict:
    msgs = [{"role": "system", "content": SYSTEM_TEST}, {"role": "user", "content": user}]
    return extract_json(llm.chat(msgs, prefix))


def cmd_patterns(arch: Arch, args):
    d = arch.dir
    user = f"""Generate between 15 and 25 test patterns for the {arch.width}-bit unsigned adder described below.
Inputs: a, b ({arch.width}-bit). Outputs: sum ({arch.width}-bit), cout. No carry-in. No coverage data is available yet.

=== DESIGN SPECIFICATION ===
{spec_text(arch)}
=== END ===

Combine directed corner cases and random-looking cases. Cover at least:
- all zeros and all ones
- one-hot and alternating-bit operands
- no carry propagation, and local carry generation
- carry propagation across multiple stages
- full propagation from the least significant bit to the most significant bit
- final carry-out equal to 0 and to 1
- representative random operand pairs
- cases aimed at THIS architecture's specific carry structure (name the structure each one targets)

Do NOT compute expected sums. Patterns are applied in the order given.
Return only JSON:
{{"patterns": [{{"id": "I01", "a": "0x....", "b": "0x....", "reason": "<behaviour this exercises>"}}]}}"""
    data = _ask_patterns(arch, user, d / "prompts" / "patterns_initial")
    pats = data["patterns"]
    for i, p in enumerate(pats, 1):
        p["id"] = f"I{i:02d}"
    tmp = d / "test_patterns_initial.json"
    tmp.write_text(json.dumps({"patterns": pats}, indent=2))
    pats = load_patterns(tmp, arch)                       # validates widths
    save_patterns(tmp, pats, arch, {"source": "LLM, no coverage feedback",
                                    "prompt": "prompts/patterns_initial_prompt.md"})
    tbgen.write(d / "testbench" / "adder16_tb_stimulus.v", tbgen.stimulus_tb(arch, pats))
    print(f"wrote {len(pats)} patterns -> {tmp} and testbench/adder16_tb_stimulus.v")


# ----------------------------------------------------------------- Phase V ---

def cmd_cov(arch: Arch, args):
    d, n = arch.dir, args.iter
    pfile = Path(args.patterns) if args.patterns else (
        d / "test_patterns_initial.json" if n == 0 else d / "coverage" / f"test_patterns_iter{n}.json")
    pfile = pfile if pfile.is_absolute() else (d / pfile)
    pats = load_patterns(pfile, arch)
    tb = d / "testbench" / "adder16_tb_stimulus.v"
    tbgen.write(tb, tbgen.stimulus_tb(arch, pats))
    shutil.copy(tb, d / "testbench" / f"adder16_tb_stimulus_iter{n}.v")
    (d / "build").mkdir(exist_ok=True)
    log = d / "logs" / f"coverage_iter{n}.log"
    log.unlink(missing_ok=True)
    steps = [
        ["iverilog", "-g2012", "-Wall", "-s", "adder16_tb_stimulus", "-o", "build/adder16.vvp",
         "final_adder16.v", "testbench/adder16_tb_stimulus.v"],
        ["vvp", "build/adder16.vvp"],
        # Icarus 13 writes `$comment ... $end` into the VCD body; Covered 0.7.10 cannot parse it.
        ["sh", "-c", "grep -v '^\\$comment' build/adder16.vcd > build/adder16_cov.vcd"],
        ["covered", "score", "-t", arch.top, "-i", "adder16_tb_stimulus.dut", "-v", "final_adder16.v",
         "-vcd", "build/adder16_cov.vcd", "-o", "build/adder16.cdd"],
        ["covered", "report", "-m", "ltc", "-d", "s", "-o", f"coverage/coverage_summary_iter{n}.rpt",
         "build/adder16.cdd"],
        ["covered", "report", "-m", "ltc", "-d", "s", "-i", "-o",
         f"coverage/coverage_summary_instance_iter{n}.rpt", "build/adder16.cdd"],
        ["covered", "report", "-m", "ltc", "-d", "v", "-i", "-o", f"coverage/coverage_detail_iter{n}.rpt",
         "build/adder16.cdd"],
    ]
    for cmd in steps:
        r = run(cmd, log, d)
        if r.returncode:
            sys.exit(f"step failed: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    mod = covparse.parse_summary((d / f"coverage/coverage_summary_iter{n}.rpt").read_text())
    inst = covparse.parse_summary((d / f"coverage/coverage_summary_instance_iter{n}.rpt").read_text())
    targets = covparse.parse_detail((d / f"coverage/coverage_detail_iter{n}.rpt").read_text())
    (d / "coverage" / f"uncovered_iter{n}.json").write_text(json.dumps(targets, indent=2))
    lsbs = covparse.declared_lsbs((d / "final_adder16.v").read_text())
    digest = covparse.condense(targets, limit=10_000, lsbs=lsbs)
    # Optional architecture-specific functional coverage (arch.json "functional_coverage").
    fc_name = json.loads((d / "arch.json").read_text()).get("functional_coverage")
    functional = None
    if fc_name:
        groups = funccov.MODELS[fc_name](pats)
        (d / "coverage" / f"functional_iter{n}.json").write_text(json.dumps(groups, indent=2))
        functional = {g: {k: v[k] for k in ("hit", "total", "percent")} for g, v in groups.items()}
        fdig = funccov.digest(groups)
        digest = "\n".join(x for x in (fdig, digest) if x)   # functional targets first
    (d / "coverage" / f"uncovered_iter{n}.txt").write_text(digest + "\n")
    hist_f = d / "coverage" / "coverage_history.json"
    hist = json.loads(hist_f.read_text()) if hist_f.exists() else []
    entry = {"iteration": n, "pattern_file": str(pfile.relative_to(d)), "pattern_count": len(pats),
             "module_level": mod, "instance_level": inst,
             "uncovered_toggle_signals": len(targets["toggle"]),
             "uncovered_comb_expressions": len(targets["comb"]),
             "uncovered_lines": len(targets["line"])}
    if functional:
        entry["functional"] = {"model": fc_name, **functional}
    hist = [h for h in hist if h["iteration"] != n] + [entry]
    hist.sort(key=lambda h: h["iteration"])
    hist_f.write_text(json.dumps(hist, indent=2))
    fmt = lambda m: "n/a" if m is None or m["percent"] is None else f"{m['percent']:.1f}% ({m['hit']}/{m['total']})"
    print(f"iter {n}: {len(pats)} patterns")
    for lvl, mm in (("module", mod), ("instance", inst)):
        print(f"  [{lvl:8}] line {fmt(mm.get('line'))} | tgl0->1 {fmt(mm.get('toggle_0to1'))} | "
              f"tgl1->0 {fmt(mm.get('toggle_1to0'))} | comb {fmt(mm.get('comb'))}")
    print(f"  uncovered: {entry['uncovered_toggle_signals']} toggle signals, "
          f"{entry['uncovered_comb_expressions']} comb sub-expressions")
    if functional:
        print("  [function] " + " | ".join(f"{g} {v['percent']:.1f}% ({v['hit']}/{v['total']})"
                                           for g, v in functional.items()))


def cmd_refine(arch: Arch, args):
    d, n = arch.dir, args.iter
    prev_p = d / "test_patterns_initial.json" if n == 1 else d / "coverage" / f"test_patterns_iter{n-1}.json"
    pats = load_patterns(prev_p, arch)
    hist = json.loads((d / "coverage" / "coverage_history.json").read_text())
    last = next(h for h in hist if h["iteration"] == n - 1)
    digest = (d / "coverage" / f"uncovered_iter{n-1}.txt").read_text()
    digest_lines = digest.splitlines()
    if len(digest_lines) > args.max_targets:
        digest = "\n".join(digest_lines[:args.max_targets]) + f"\n... ({len(digest_lines) - args.max_targets} more)"
    hx = lambda v: f"0x{v:0{arch.hexdigits}X}"
    cur = "\n".join(f"{p['id']}: a={hx(p['a'])} b={hx(p['b'])}  # {p.get('reason', '')}" for p in pats)
    func_note = ""
    if last.get("functional"):
        func_note = (f"\nFunctional coverage ({last['functional']['model']}, computed from the operands): "
                     f"{json.dumps({k: v for k, v in last['functional'].items() if k != 'model'})}\n"
                     "Lines starting with FUNC are functional-coverage bins that no pattern has hit yet. "
                     "Each one names the exact operand condition required; hitting them matters more than "
                     "the structural targets, because each FUNC near-skip bin is the condition under which a "
                     "specific wiring bug would change the output.\n")
    user = f"""You are improving the test set of a {arch.width}-bit adder using coverage feedback from the Covered tool.

=== DESIGN SPECIFICATION (the RTL follows it; instance and signal names below come from the RTL) ===
{spec_text(arch)}
=== END ===

Current patterns, applied IN THIS ORDER (toggle coverage needs a signal to go 0->1 AND 1->0 between
consecutive patterns, so the order and the values of neighbouring patterns matter):
{cur}

Current coverage (instance level): {json.dumps(last['instance_level'])}
{func_note}
Uncovered targets (instance paths are relative to the testbench; `dut` is the {arch.top} instance):
{digest}

Task:
1. Propose at most {args.max_new} ADDITIONAL patterns, appended after the existing ones. Do not repeat or remove existing patterns.
2. Map every new pattern to the specific uncovered target(s) it is designed to hit, and explain why its operand bits do that.
3. If a target is structurally unreachable (for example a signal tied to a constant), do not make a pattern for it; list it under "unreachable" with the reason.
Do NOT compute expected sums.

Return only JSON:
{{"new_patterns": [{{"a": "0x....", "b": "0x....", "targets": ["<target>"], "reason": "<why these operands hit it>"}}],
  "unreachable": [{{"target": "<target>", "why": "<reason>"}}]}}"""
    data = _ask_patterns(arch, user, d / "prompts" / f"patterns_refine_iter{n}")
    new = data.get("new_patterns", [])
    for i, p in enumerate(new, 1):
        p["id"] = f"C{n}_{i:02d}"
    tmp = d / "coverage" / f"new_patterns_iter{n}.json"
    tmp.write_text(json.dumps({"patterns": new, "unreachable": data.get("unreachable", [])}, indent=2))
    new = load_patterns(tmp, arch)
    save_patterns(tmp, new, arch, {"unreachable": data.get("unreachable", []),
                                   "prompt": f"prompts/patterns_refine_iter{n}_prompt.md"})
    save_patterns(d / "coverage" / f"test_patterns_iter{n}.json", pats + new, arch,
                  {"source": f"initial + coverage-guided iterations 1..{n}"})
    print(f"iter {n}: +{len(new)} patterns ({len(pats)} -> {len(pats) + len(new)})")
    args.patterns = None
    cmd_cov(arch, args)


# ---------------------------------------------------------------- Phase VI ---

def label(pats: list[dict], arch: Arch) -> list[dict]:
    out = []
    for p in pats:
        s, c = golden(p["a"], p["b"], arch.width)
        q = dict(p)
        q["expected_sum"], q["expected_cout"] = s, c
        out.append(q)
    return out


def run_final(arch: Arch, pats: list[dict], rtl: Path, tb_path: Path, name: str, log: Path) -> dict:
    d = arch.dir
    tbgen.write(tb_path, tbgen.final_tb(arch, pats, name=name))
    vvp = d / "build" / f"{name}_{log.stem}.vvp"
    vvp.parent.mkdir(exist_ok=True)
    log.unlink(missing_ok=True)
    c = run(["iverilog", "-g2012", "-Wall", "-s", name, "-o", str(vvp.relative_to(d)),
             str(rtl.relative_to(d)), str(tb_path.relative_to(d))], log, d)
    if c.returncode:
        return {"result": "COMPILE ERROR", "log": str(log.relative_to(d))}
    r = run(["vvp", str(vvp.relative_to(d))], log, d)
    mism = [l for l in r.stdout.splitlines() if l.startswith("MISMATCH")]
    m = re.search(r"RESULT: (\d+)/(\d+) passed, (\d+) failed", r.stdout)
    return {"result": "PASS" if "ALL TESTS PASSED" in r.stdout else "FAIL",
            "passed": int(m.group(1)) if m else None, "total": int(m.group(2)) if m else None,
            "failed": int(m.group(3)) if m else None, "first_mismatch": mism[0] if mism else None,
            "mismatches": mism, "log": str(log.relative_to(d))}


def optimized_file(arch: Arch) -> Path:
    hist = json.loads((arch.dir / "coverage" / "coverage_history.json").read_text())
    return arch.dir / hist[-1]["pattern_file"]


def cmd_golden(arch: Arch, args):
    d = arch.dir
    opt = optimized_file(arch)
    pats = load_patterns(opt, arch)
    save_patterns(d / "test_patterns_optimized.json", pats, arch, {"source": str(opt.relative_to(d))})
    gl = label(pats, arch)
    save_patterns(d / "test_patterns_with_golden.json", gl, arch,
                  {"golden_model": "golden_model.py", "source": str(opt.relative_to(d))})
    res = run_final(arch, gl, d / "final_adder16.v", d / "testbench" / "adder16_tb_final.v",
                    "adder16_tb_final", d / "logs" / "final_sim.log")
    (d / "logs" / "final_result.json").write_text(json.dumps(res, indent=2))
    print(f"final self-checking TB: {res['result']} ({res.get('passed')}/{res.get('total')})")
    for m in res.get("mismatches", [])[:10]:
        print("  ", m)


def cmd_stress(arch: Arch, args):
    d = arch.dir
    rng = random.Random(args.seed)
    pats = [{"id": f"R{i:04d}", "a": rng.getrandbits(arch.width), "b": rng.getrandbits(arch.width),
             "reason": "uniform random"} for i in range(args.n)]
    gl = label(pats, arch)
    save_patterns(d / "testbench" / "stress_patterns.json", gl, arch, {"seed": args.seed})
    res = run_final(arch, gl, d / "final_adder16.v", d / "testbench" / "adder16_tb_stress.v",
                    "adder16_tb_stress", d / "logs" / "stress_sim.log")
    res["seed"] = args.seed
    (d / "logs" / "stress_result.json").write_text(json.dumps(res, indent=2))
    print(f"random stress ({args.n} pairs, seed {args.seed}): {res['result']} ({res.get('passed')}/{res.get('total')})")


# --------------------------------------------------------------- Phase VII ---

def cmd_bug(arch: Arch, args):
    d = arch.dir
    buggy = d / args.buggy
    out = {"buggy_rtl": args.buggy}
    for tag, pf in (("initial", d / "test_patterns_initial.json"), ("optimized", optimized_file(arch))):
        gl = label(load_patterns(pf, arch), arch)
        res = run_final(arch, gl, buggy, d / "bug_experiment" / f"adder16_tb_bug_{tag}.v",
                        f"adder16_tb_bug_{tag}", d / "bug_experiment" / f"bug_sim_{tag}.log")
        res["detected"] = res["result"] == "FAIL"
        res["pattern_file"] = str(pf.relative_to(d))
        out[tag] = res
        print(f"{tag:9}: {'DETECTED' if res['detected'] else 'missed  '} "
              f"({res.get('failed')} of {res.get('total')} vectors fail) first: {res.get('first_mismatch')}")
    # restore check: the correct DUT must still pass the same optimized pattern set
    gl = label(load_patterns(optimized_file(arch), arch), arch)
    res = run_final(arch, gl, d / "final_adder16.v", d / "bug_experiment" / "adder16_tb_restore.v",
                    "adder16_tb_restore", d / "bug_experiment" / "restore_sim.log")
    out["restored_correct_dut"] = res["result"]
    print("restored correct DUT:", res["result"])
    (d / "bug_experiment" / "bug_result.json").write_text(json.dumps(out, indent=2))


def cmd_versions(_, __):
    import platform
    import subprocess
    out = []
    for cmd in (["iverilog", "-V"], ["covered", "-v"], ["python3", "--version"]):
        p = subprocess.run(cmd, capture_output=True, text=True)
        out.append(f"$ {' '.join(cmd)}\n{(p.stdout + p.stderr).strip().splitlines()[0]}")
    out.append(f"platform: {platform.platform()}")
    out.append(f"llm_config: {json.dumps(llm.load_config())}")
    (PROJECT / "tool_versions.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["versions", "smoke-tb", "rtl", "audit", "patterns", "cov", "refine",
                                    "golden", "stress", "bug"])
    ap.add_argument("arch", nargs="?")
    ap.add_argument("--iter", type=int, default=0)
    ap.add_argument("--patterns")
    ap.add_argument("--max-iter", type=int, default=5)
    ap.add_argument("--start", type=int)
    ap.add_argument("--max-new", type=int, default=12)
    ap.add_argument("--max-targets", type=int, default=150)
    ap.add_argument("--rtl")
    ap.add_argument("--spec", help="rtl: alternate spec file (relative to the arch dir)")
    ap.add_argument("--tag", help="rtl: write to experiments/<tag>/ instead of the main flow")
    ap.add_argument("--reaudit", action="store_true",
                    help="rtl: re-audit the last saved iteration with the current checks before continuing")
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--buggy", default="bug_experiment/buggy_adder16.v")
    args = ap.parse_args()
    arch = load_arch(args.arch) if args.arch else None
    {"versions": cmd_versions, "smoke-tb": cmd_smoke_tb, "rtl": cmd_rtl, "audit": cmd_audit,
     "patterns": cmd_patterns, "cov": cmd_cov, "refine": cmd_refine, "golden": cmd_golden,
     "stress": cmd_stress, "bug": cmd_bug}[args.cmd](arch, args)


if __name__ == "__main__":
    try:
        main()
    except llm.LLMUnavailable as e:
        sys.exit(f"LLM unavailable: {e}")
