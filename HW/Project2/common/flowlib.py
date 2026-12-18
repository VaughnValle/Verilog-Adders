"""Shared steps for Project 2: regression, formal equivalence, synthesis, architecture guard.

All commands run with cwd = HW/Project2 and relative paths, and every command line is written to
its log, so each result can be reproduced by re-typing the logged command.
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # HW/Project2
P1_SCRIPTS = ROOT.parent / "Project1" / "scripts"

ARCHS = {"CSkipA": "CSkipA16", "KSA": "KSA16"}
BENIGN_IVERILOG = ("no explicit time unit", "time precision", "Affected design elements",
                   "-- module", "This may cause confusing timing")


def rel(p: Path) -> str:
    return str(Path(p).resolve().relative_to(ROOT))


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_config() -> dict:
    return json.loads((ROOT / "common" / "config.json").read_text())


def save_config(cfg: dict):
    (ROOT / "common" / "config.json").write_text(json.dumps(cfg, indent=2) + "\n")


def run(cmd: list[str], log: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    log.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        p = subprocess.CompletedProcess(cmd, 124, e.stdout or "", (e.stderr or "") + "\nTIMEOUT")
    with log.open("a") as f:
        f.write(f"$ (cd HW/Project2; {shlex.join(cmd)})\n{p.stdout}{p.stderr}"
                f"[exit {p.returncode}, {time.time() - t0:.2f}s]\n\n")
    return p


def fill(template: Path, mapping: dict, out: Path) -> Path:
    text = Path(template).read_text()
    for k, v in mapping.items():
        text = text.replace(f"@{k}@", str(v))
    left = re.findall(r"@[A-Z_]+@", text)
    if left:
        raise ValueError(f"unfilled placeholders {left} in {template}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    return out


# ------------------------------------------------------------------------- regression ---

def regression(arch: str, rtl: Path, outdir: Path) -> dict:
    """Compile the candidate with the FIXED regression testbench and run every vector."""
    base = ROOT / arch / "baseline"
    tb = base / "regression_tb.v"
    vvp = outdir / "build" / "regression.vvp"
    vvp.parent.mkdir(parents=True, exist_ok=True)
    clog, slog = outdir / "compile.log", outdir / "sim.log"
    for f in (clog, slog):
        f.unlink(missing_ok=True)
    cfg = load_config()
    c = run(["iverilog", *cfg["iverilog_flags"], "-s", "adder16_tb_regression", "-o", rel(vvp),
             rel(rtl), rel(tb)], clog)
    out = (c.stdout + c.stderr).strip()
    warn = [l for l in out.splitlines() if ("warning" in l.lower() or l.startswith("       :"))
            and not any(b in l for b in BENIGN_IVERILOG)]
    res = {"compile": "pass" if c.returncode == 0 else "fail", "compile_log": rel(clog),
           "compile_warnings": warn, "compile_output": out[-4000:]}
    if c.returncode:
        res["simulation"] = "not run"
        return res
    s = run(["vvp", rel(vvp)], slog)
    m = re.search(r"RESULT: (\d+)/(\d+) passed, (\d+) failed", s.stdout)
    mism = [l for l in s.stdout.splitlines() if l.startswith("MISMATCH")]
    ok = (s.returncode == 0 and m is not None and int(m.group(3)) == 0
          and "ALL TESTS PASSED" in s.stdout and not re.search(r"\b[xXzZ]\b", " ".join(mism)))
    res.update({"simulation": "pass" if ok else "fail", "sim_log": rel(slog),
                "vectors_passed": int(m.group(1)) if m else None,
                "vectors_total": int(m.group(2)) if m else None,
                "vectors_failed": int(m.group(3)) if m else None,
                "first_mismatches": mism[:5]})
    return res


# ------------------------------------------------------------------------ equivalence ---

def _equiv_once(template: Path, gold: Path, gate: Path, top: str, script: Path, log: Path,
                extra: dict | None = None) -> dict:
    fill(template, {"GOLD": rel(gold), "GATE": rel(gate), "TOP": top, **(extra or {})}, script)
    log.unlink(missing_ok=True)
    p = subprocess.run(["yosys", "-q", "-l", rel(log), rel(script)], cwd=ROOT,
                       capture_output=True, text=True, timeout=600)
    text = log.read_text(errors="replace") if log.exists() else ""
    total = re.findall(r"Found (\d+) \$equiv cells in", text)
    unproven = re.findall(r"Found a total of (\d+) unproven", text)
    passed = p.returncode == 0 and "Equivalence successfully proven" in text
    with log.open("a") as f:
        f.write(f"\n# command: (cd HW/Project2; yosys -q -l {rel(log)} {rel(script)})  exit {p.returncode}\n")
    return {"status": "pass" if passed else "fail", "exit": p.returncode,
            "equiv_cells": int(total[-1]) if total else None,
            "unproven": 0 if passed else (int(unproven[-1]) if unproven else None),
            "script": rel(script), "log": rel(log),
            "unproven_examples": re.findall(r"Unproven \$equiv \S+: (\S+ \S+)", text)[:6]}


def equivalence(arch: str, gate: Path, outdir: Path) -> dict:
    """Gate (used for acceptance): port-level equivalence vs the frozen baseline.
    Also records the PDF's original template result for transparency."""
    cfg = load_config()
    gold = ROOT / arch / "baseline" / "adder16_baseline.v"
    top = ARCHS[arch]
    d = outdir / "equiv"
    used = _equiv_once(ROOT / cfg["equiv_template"], gold, gate, top, d / "equiv_run.ys", d / "equiv.log")
    orig = _equiv_once(ROOT / cfg["equiv_template_pdf_original"], gold, gate, top,
                       d / "equiv_run_pdf_original.ys", d / "equiv_pdf_original.log")
    return {**used, "pdf_original_template": {k: orig[k] for k in
                                               ("status", "exit", "equiv_cells", "unproven",
                                                "unproven_examples", "log")}}


def gl_equivalence(arch: str, rtl: Path, mapped: Path, outdir: Path) -> dict:
    cfg = load_config()
    d = outdir / "equiv"
    return _equiv_once(ROOT / cfg["gl_equiv_template"], rtl, mapped, ARCHS[arch],
                       d / "gl_equiv_run.ys", d / "gl_equiv.log", {"LIB": cfg["liberty"]})


# -------------------------------------------------------------------------- synthesis ---

def synthesize(arch: str, rtl: Path, outdir: Path, delay_ps=None, calibration=False) -> dict:
    """Run the frozen synthesis script and parse it (fail closed)."""
    import parse_reports
    cfg = load_config()
    if delay_ps is None and not calibration:
        delay_ps = cfg["delay_ps"]
        if delay_ps is None:
            raise RuntimeError("delay_ps not set: run `python3 common/baseline.py calibrate` first")
    d = outdir / "synth"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.iterdir():
        if f.is_file():
            f.unlink()
    script = d / "synth_run.ys"
    tmpl = ROOT / cfg["synth_template"]
    if calibration:                       # natural delay: same script without the -D target
        t = d / "synth_template_calibration.ys"
        t.write_text(tmpl.read_text().replace(" -D @DELAY_PS@", ""))
        tmpl = t
    fill(tmpl, {"RTL": rel(rtl), "TOP": ARCHS[arch], "LIB": cfg["liberty"], "ABC_CONSTR": cfg["abc_constr"],
                "DELAY_PS": delay_ps, "STAT_TXT": rel(d / "stat.txt"), "STAT_JSON": rel(d / "stat.json"),
                "MAPPED_NETLIST": rel(d / "mapped.v")}, script)
    log = d / "yosys.log"
    cmd = ["yosys", "-q", "-l", rel(log), rel(script)]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=900)
    (d / "command.txt").write_text(f"(cd HW/Project2; {shlex.join(cmd)})\nexit {p.returncode}\n"
                                   f"stderr:\n{p.stderr}")
    res = {"exit": p.returncode, "script": rel(script), "log": rel(log), "command": shlex.join(cmd),
           "delay_target_ps": None if calibration else delay_ps,
           "hashes": {"synth_script_template": sha256(ROOT / cfg["synth_template"]),
                      "abc_constr": sha256(ROOT / cfg["abc_constr"]),
                      "liberty": sha256(ROOT / cfg["liberty"])}}
    if res["hashes"]["liberty"] != cfg["liberty_sha256"]:
        res.update(status="fail", reason="Liberty checksum differs from the experiment configuration")
        return res
    if p.returncode != 0:
        res.update(status="fail", reason=f"yosys exit {p.returncode}: {p.stderr.strip()[-500:]}")
        return res
    try:
        res["metrics"] = parse_reports.parse(d / "stat.json", log, ARCHS[arch], cfg["liberty"])
        res["status"] = "pass"
    except parse_reports.ParseError as e:
        res.update(status="fail", reason=f"parse: {e}")
    return res


# ----------------------------------------------------------------- architecture guard ---

def strip_comments(src: str) -> str:
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", " ", src, flags=re.S))


def forbidden_constructs(src: str) -> list[str]:
    code = strip_comments(src)
    body = re.sub(r"\bfor\s*\([^)]*\)", "for()", code)
    prev = None
    while prev != body:
        prev = body
        body = re.sub(r"\[[^\[\]]*\]", "[]", body)
    body = re.sub(r"\b(localparam|parameter)\b[^;]*;", "", body)
    body = re.sub(r"\d+'[bBhHdDoO][0-9a-fA-F_xXzZ]+", "0", body)
    out = []
    for n, line in enumerate(body.splitlines(), 1):
        if ("assign" in line or re.search(r"\bwire\b[^;]*=", line)) and \
                re.search(r"(?<![<>=!])[+*/%](?![:=])|(?<![<>=!\-])-(?![:>=])", line):
            out.append(f"arithmetic operator in a data assignment (line {n}): {line.strip()}")
    for kw, why in [(r"\balways\b", "always block"), (r"\binitial\b", "initial block"),
                    (r"\b(posedge|negedge)\b", "clock edge / state"), (r"\breg\b", "reg (state)"),
                    (r"\$\w+", "system task"), (r"#\s*\d", "delay")]:
        if re.search(kw, code):
            out.append(why)
    return out


def instance_counts(src: str) -> dict[str, int]:
    code = strip_comments(src)
    mods = set(re.findall(r"\bmodule\s+(\w+)", code))
    counts = {}
    for m in re.finditer(r"\b(\w+)\s+(?:#\s*\([^;]*?\)\s*)?\w+\s*(?:\[[^\]]*\])?\s*\(", code):
        if m.group(1) in mods:
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return counts


def arch_guard(arch: str, rtl: Path) -> dict:
    """Automated part of the architecture-preserving-track check (manual review still required).

    CSkipA: no arithmetic shortcut; a full-adder cell; at least 2 skip-logic instances
            (a module whose name contains 'skip'); ports unchanged.
    KSA:    no arithmetic shortcut; prefix-operator cells (module names containing 'circle',
            'prefix', 'black' or 'gray') with at least 15 instances (fewer would no longer be a
            parallel-prefix tree for 16 bits); ports unchanged.
    """
    src = Path(rtl).read_text()
    problems = forbidden_constructs(src)
    code = strip_comments(src)
    top = ARCHS[arch]
    hdr = re.search(rf"\bmodule\s+{top}\s*\((.*?)\)\s*;", code, re.S)
    if not hdr:
        problems.append(f"top module {top} missing")
    else:
        norm = re.sub(r"\s+", " ", hdr.group(1)).strip()
        want = [("output", "[15:0]", "sum"), ("output", "", "cout"), ("input", "[15:0]", "a"),
                ("input", "[15:0]", "b")]
        for d_, w, n in want:
            if not re.search(rf"\b{d_}\b(\s+wire)?\s*{re.escape(w)}\s*([\w\s,\[\]:]*?\b)?{n}\b", norm):
                problems.append(f"port `{d_} {w} {n}` not found unchanged in the {top} header")
    counts = instance_counts(src)
    if arch == "CSkipA":
        skip = sum(v for k, v in counts.items() if "skip" in k.lower())
        fa = [k for k in counts if re.fullmatch(r"(fa|full_?adder)\w*", k, re.I)]
        if skip < 2:
            problems.append(f"only {skip} skip-logic instance(s): no longer a carry-skip adder")
        if not fa:
            problems.append("no full-adder cell instances: ripple blocks missing")
    else:
        pre = sum(v for k, v in counts.items() if re.search(r"circle|prefix|black|gray|grey", k, re.I))
        if pre < 15:
            problems.append(f"only {pre} prefix-operator instance(s): not a 16-bit parallel-prefix tree")
    return {"status": "pass" if not problems else "fail", "problems": problems,
            "instance_counts": counts}
