"""Automated part of the Phase III architecture audit.

Checks that can be mechanised:
  * forbidden behavioural constructs (arithmetic operators on data, always/initial blocks,
    clocks, regs, system tasks)  -> HARD violations, fed back to the repair loop
  * module inventory and the elaborated instance tree (from a VCD of the DUT)
  * instance counts per module type, so you can confirm "every bit covered exactly once"

The judgement calls (does the carry/prefix structure match the spec?) stay manual:
the report ends with the PDF's checklist for you to fill in.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from common import Arch
import tbgen


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def _strip_index_and_loops(src: str) -> str:
    """Remove contexts where + - * are legal structural index arithmetic."""
    src = re.sub(r"\bfor\s*\([^)]*\)", "for()", src)            # genvar loop headers
    prev = None
    while prev != src:                                           # nested [ ... ] selects
        prev = src
        src = re.sub(r"\[[^\[\]]*\]", "[]", src)
    src = re.sub(r"\blocalparam\b[^;]*;", "", src)               # constant parameter math
    src = re.sub(r"\bparameter\b[^;]*;", "", src)
    src = re.sub(r"#\s*\([^)]*\)", "", src)                     # parameter overrides
    src = re.sub(r"\d+'[bBhHdDoO][0-9a-fA-FxXzZ_]+", "0", src)    # sized literals
    return src


def static_checks(src: str) -> tuple[list[str], list[str]]:
    code = strip_comments(src)
    body = _strip_index_and_loops(code)
    hard, warn = [], []
    for n, line in enumerate(body.splitlines(), 1):
        is_data_assign = "assign" in line or re.search(r"\bwire\b[^;]*=", line)
        if is_data_assign and re.search(r"(?<![<>=!])[+*/%](?![:=])|(?<![<>=!\-])-(?![:>=])", line):
            hard.append(f"line {n}: arithmetic operator in a data assignment (behavioural shortcut?): "
                        f"{code.splitlines()[n-1].strip()}")
    for kw, msg in [(r"\balways\b", "behavioural always block"),
                    (r"\binitial\b", "initial block in RTL"),
                    (r"\b(posedge|negedge)\b", "clock/edge -> sequential logic"),
                    (r"\$\w+", "system task/function in RTL")]:
        for m in re.finditer(kw, code):
            ln = code[:m.start()].count("\n") + 1
            hard.append(f"line {ln}: {msg}: {code.splitlines()[ln-1].strip()}")
    for m in re.finditer(r"\breg\b", code):
        ln = code[:m.start()].count("\n") + 1
        warn.append(f"line {ln}: `reg` declared (state/latch risk in combinational design)")
    return hard, warn


def modules(src: str) -> dict[str, str]:
    code = strip_comments(src)
    return {m.group(1): m.group(0) for m in re.finditer(r"\bmodule\s+(\w+)", code)}


def instance_types(src: str) -> dict[str, str]:
    """Map instance leaf name -> module type, from instantiation statements."""
    code = strip_comments(src)
    mods = set(modules(src))
    out = {}
    for m in re.finditer(r"\b(\w+)\s+(?:#\s*\([^;]*?\)\s*)?(\w+)\s*(?:\[[^\]]*\])?\s*\(", code):
        if m.group(1) in mods:
            out[m.group(2)] = m.group(1)
    return out


def instance_tree(arch: Arch, rtl: Path, build: Path) -> list[str]:
    """Elaborate the DUT under an empty stimulus TB and read scope names from the VCD."""
    build.mkdir(parents=True, exist_ok=True)
    tb = build / "audit_tb.v"
    vcd = build / "audit.vcd"
    tb.write_text(tbgen.stimulus_tb(arch, [], vcd=str(vcd)))
    vvp = build / "audit.vvp"
    r = subprocess.run(["iverilog", "-g2012", "-s", "adder16_tb_stimulus", "-o", str(vvp), str(rtl), str(tb)],
                       capture_output=True, text=True)
    if r.returncode:
        return []
    subprocess.run(["vvp", str(vvp)], capture_output=True, text=True)
    stack, scopes = [], []
    for line in vcd.read_text().splitlines():
        m = re.match(r"\$scope \w+ (\S+) \$end", line)
        if m:
            stack.append(m.group(1))
            scopes.append(".".join(stack))
        elif line.startswith("$upscope"):
            stack.pop()
        elif line.startswith("$enddefinitions"):
            break
    return scopes


def audit(arch: Arch, rtl: Path) -> tuple[str, list[str]]:
    src = rtl.read_text()
    hard, warn = static_checks(src)
    mods = modules(src)
    itypes = instance_types(src)
    with tempfile.TemporaryDirectory() as td:
        scopes = instance_tree(arch, rtl, Path(td))
    counts = Counter()
    tree = []
    for s in scopes:
        leaf = s.split(".")[-1]
        base = re.sub(r"\[\d+\]$", "", leaf)
        typ = itypes.get(base, "(generate block)" if leaf not in itypes and base not in itypes else "")
        if typ and typ != "(generate block)":
            counts[typ] += 1
        depth = s.count(".")
        tree.append(f"{'  ' * depth}{leaf}  {('<' + typ + '>') if typ else ''}")

    md = [f"# Automated architecture audit: `{rtl.name}`", "",
          f"Top module expected: `{arch.top}` ({arch.width}-bit)", "",
          "## Hard violations (behavioural shortcuts / state)", ""]
    md += [f"- {h}" for h in hard] or ["- none"]
    md += ["", "## Warnings", ""] + ([f"- {w}" for w in warn] or ["- none"])
    md += ["", "## Modules defined", ""] + [f"- `{m}`" for m in mods]
    md += ["", "## Instance count per module type (elaborated)", "", "| Module | Instances |", "|---|---|"]
    md += [f"| `{k}` | {v} |" for k, v in sorted(counts.items())]
    md += ["", "## Elaborated instance tree", "", "```", *tree, "```", "",
           "## Manual audit checklist (fill in)", "",
           "- [ ] Required hierarchy and submodules exist (compare with spec)",
           "- [ ] Carry / prefix structure matches the specification",
           "- [ ] Widths and indices correct",
           "- [ ] Repeated instances cover all bits exactly once",
           "- [ ] No behavioural shortcut replaced the architecture",
           "- [ ] No latches, clocks, or state",
           "- [ ] Every output driven for every input combination", ""]
    if arch.top not in mods:
        hard.append(f"top module `{arch.top}` not defined")
    return "\n".join(md), hard


if __name__ == "__main__":
    import sys
    from common import load_arch
    a = load_arch(sys.argv[1])
    report, hard = audit(a, Path(sys.argv[2]))
    print(report)
    sys.exit(1 if hard else 0)
