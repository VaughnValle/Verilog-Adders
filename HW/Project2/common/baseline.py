#!/usr/bin/env python3
"""Phase I: freeze and reproduce the two baselines.

    python3 common/baseline.py freeze      # copy Project 1 RTL/evidence, build the fixed regression TB
    python3 common/baseline.py verify      # regression + self-equivalence on both baselines
    python3 common/baseline.py calibrate   # natural ABC delay (no -D) -> fix delay_ps in config.json
    python3 common/baseline.py measure     # synthesize each baseline twice, check determinism, record A0/D0
"""
from __future__ import annotations

import json
import re
import shutil
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowlib as F

ROOT = F.ROOT
P1 = ROOT.parent / "Project1"
sys.path.insert(0, str(P1 / "scripts"))
sys.path.insert(0, str(P1))


def freeze():
    import tbgen
    from common import load_arch, load_patterns
    from golden_model import golden
    for arch, top in F.ARCHS.items():
        src, dst = P1 / arch, ROOT / arch / "baseline"
        dst.mkdir(parents=True, exist_ok=True)
        rtl = dst / "adder16_baseline.v"
        if rtl.exists():
            rtl.chmod(0o644)
        shutil.copy(src / "final_adder16.v", rtl)
        rtl.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)          # read-only during Project 2
        ev = dst / "project1_evidence"
        ev.mkdir(exist_ok=True)
        for f in ("source_architecture_analysis.md", "spec_versions/adder16_spec_v1.md",
                  "logs/final_result.json", "logs/stress_result.json", "bug_experiment/bug_result.json",
                  "coverage/coverage_history.md", "logs/structure_check.log"):
            shutil.copy(src / f, ev / Path(f).name)

        a = load_arch(src)
        smoke_src = (src / "smoke_verification" / "adder16_tb_smoke.v").read_text()
        smoke = [(int(x, 16), int(y, 16)) for x, y in
                 re.findall(r"a = 16'h([0-9A-F]+); b = 16'h([0-9A-F]+)", smoke_src)]
        pats = [{"id": f"S{i:02d}", "a": x, "b": y, "reason": "Project 1 smoke vector"}
                for i, (x, y) in enumerate(smoke)]
        pats += load_patterns(src / "test_patterns_with_golden.json", a)          # initial + coverage-refined
        pats += load_patterns(src / "testbench" / "stress_patterns.json", a)      # 1000 random, seed 2026
        for p in pats:
            p["expected_sum"], p["expected_cout"] = golden(p["a"], p["b"], 16)
        (dst / "regression_tb.v").write_text(tbgen.final_tb(a, pats, name="adder16_tb_regression"))
        (dst / "regression_vectors.json").write_text(json.dumps({
            "sources": ["Project 1 smoke vectors (13)", "Project 1 test_patterns_with_golden.json "
                        "(initial + coverage-refined)", "Project 1 stress_patterns.json (1000 random, seed 2026)"],
            "expected_values": "Project1/golden_model.py", "count": len(pats),
            "vectors": [{k: (f"0x{v:04X}" if k in ("a", "b", "expected_sum") else v) for k, v in p.items()}
                        for p in pats]}, indent=1))
        (dst / "baseline_info.json").write_text(json.dumps({
            "architecture": arch, "top": top, "source": f"Project1/{arch}/final_adder16.v",
            "rtl_sha256": F.sha256(rtl), "regression_tb_sha256": F.sha256(dst / "regression_tb.v"),
            "regression_vectors": len(pats)}, indent=2))
        print(f"{arch}: froze {top}, regression TB with {len(pats)} vectors")


def verify():
    for arch in F.ARCHS:
        b = ROOT / arch / "baseline"
        rtl = b / "adder16_baseline.v"
        r = F.regression(arch, rtl, b / "verification")
        e = F.equivalence(arch, rtl, b / "verification")
        g = F.arch_guard(arch, rtl)
        out = {"regression": r, "self_equivalence": e, "arch_guard": g}
        (b / "verification" / "baseline_verification.json").write_text(json.dumps(out, indent=2))
        print(f"{arch}: compile {r['compile']} (warnings: {len(r['compile_warnings'])}), "
              f"regression {r['simulation']} {r.get('vectors_passed')}/{r.get('vectors_total')}, "
              f"self-equivalence {e['status']} ({e['equiv_cells']} cells; PDF template: "
              f"{e['pdf_original_template']['status']}), guard {g['status']}")


def calibrate():
    cfg = F.load_config()
    nat = {}
    for arch in F.ARCHS:
        b = ROOT / arch / "baseline"
        s = F.synthesize(arch, b / "adder16_baseline.v", b / "calibration", calibration=True)
        if s["status"] != "pass":
            sys.exit(f"{arch} calibration failed: {s.get('reason')}")
        nat[arch] = s["metrics"]["delay"]["value"]
        (b / "calibration" / "calibration.json").write_text(json.dumps(s, indent=2))
        print(f"{arch}: natural delay {nat[arch]} ps, area {s['metrics']['area']['value']}")
    d = int(round(0.5 * min(nat.values()) / 10.0) * 10)
    cfg["delay_ps"] = d
    cfg["delay_ps_calibration"] = {"natural_delay_ps": nat, "chosen": d}
    F.save_config(cfg)
    print(f"delay_ps fixed at {d} ps (50% of the faster baseline's natural delay, rounded to 10 ps)")


def measure():
    for arch in F.ARCHS:
        b = ROOT / arch / "baseline"
        runs = []
        for i in (1, 2):
            s = F.synthesize(arch, b / "adder16_baseline.v", b / f"synth_run{i}")
            if s["status"] != "pass":
                sys.exit(f"{arch} run {i} failed: {s.get('reason')}")
            runs.append(s)
        key = lambda s: (s["metrics"]["area"]["value"], s["metrics"]["delay"]["value"],
                         s["metrics"]["cell_count"]["value"], json.dumps(s["metrics"]["cell_mix"]))
        same = key(runs[0]) == key(runs[1])
        gl = F.gl_equivalence(arch, b / "adder16_baseline.v", b / "synth_run1" / "synth" / "mapped.v",
                              b / "synth_run1")
        m = runs[0]["metrics"]
        rec = {"architecture": arch, "top": F.ARCHS[arch], "A0_um2": m["area"]["value"],
               "D0_ps": m["delay"]["value"], "cell_count": m["cell_count"]["value"], "cell_mix": m["cell_mix"],
               "deterministic_two_runs": same, "mapped_netlist_equivalence": gl["status"],
               "delay_target_ps": runs[0]["delay_target_ps"], "runs": [r["log"] for r in runs],
               "hashes": runs[0]["hashes"]}
        (b / "metrics.json").write_text(json.dumps(rec, indent=2))
        print(f"{arch}: A0 = {rec['A0_um2']} um^2, D0 = {rec['D0_ps']} ps, cells = {rec['cell_count']}, "
              f"two runs identical: {same}, mapped-netlist equivalence: {gl['status']}")
        if not same:
            sys.exit("non-deterministic synthesis: stop and investigate (PDF Phase I)")


if __name__ == "__main__":
    {"freeze": freeze, "verify": verify, "calibrate": calibrate, "measure": measure}[sys.argv[1]]()
