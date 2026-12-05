"""Spec-conformance audit (architecture fidelity) for CSkipA16 and KSA16.

Encodes the student's spec v1 (spec_versions/adder16_spec_v1.md) as mechanical checks:
module port names, required internal wires, leaf-cell equations, every instance and every
connection. The smoke test can't see naming/structure deviations; this can.

Used two ways:
  * standalone:   python3 scripts/structure_check.py <ARCH_DIR> [rtl.v]
  * by flow.py rtl: failures are fed back to the repair loop as an architecture-audit diagnostic.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


# ------------------------------------------------------------------ parsing ---

def _code(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def modules(src: str) -> dict[str, tuple[str, str]]:
    """name -> (header port list, body)."""
    return {m.group(1): (m.group(2), m.group(3)) for m in
            re.finditer(r"\bmodule\s+(\w+)\s*\((.*?)\)\s*;(.*?)\bendmodule\b", _code(src), re.S)}


def port_names(header: str) -> set[str]:
    names = set()
    for part in header.split(","):
        toks = re.findall(r"[A-Za-z_]\w*", re.sub(r"\[[^\]]*\]", "", part))
        toks = [t for t in toks if t not in ("input", "output", "inout", "wire", "reg")]
        if toks:
            names.add(toks[-1])
    return names


def wires(body: str) -> set[str]:
    out = set()
    for m in re.finditer(r"\bwire\b([^;]*);", body):
        decl = re.sub(r"\[[^\]]*\]", "", m.group(1)).split("=")[0]
        out |= set(re.findall(r"[A-Za-z_]\w*", decl))
    return out


def wire_decls(body: str) -> list[str]:
    return [re.sub(r"\s+", "", m.group(1)) for m in re.finditer(r"\bwire\b([^;]*);", body)]


def assigns(body: str) -> set[str]:
    return {re.sub(r"\s+", "", m.group(1)) for m in re.finditer(r"\bassign\b([^;]*);", body)}


def instances(body: str, module: str) -> dict[str, dict[str, str]]:
    out = {}
    for m in re.finditer(rf"\b{module}\s+(\w+)\s*\((.*?)\)\s*;", body, re.S):
        out[m.group(1)] = {p: re.sub(r"\s+", "", v)
                           for p, v in re.findall(r"\.(\w+)\s*\(([^()]*)\)", m.group(2))}
    return out


class Checker:
    def __init__(self, src: str):
        self.mods = modules(src)
        self.errors: list[str] = []

    def module(self, name, ports, wires_req=(), eqs=()):
        if name not in self.mods:
            self.errors.append(f"module `{name}` missing")
            return None
        header, body = self.mods[name]
        got = port_names(header)
        if got != set(ports):
            self.errors.append(f"module `{name}` ports are {sorted(got)}, spec says {sorted(ports)}")
        missing = set(wires_req) - wires(body)
        if missing:
            self.errors.append(f"module `{name}` lacks internal wire(s) {sorted(missing)} required by the spec")
        if eqs:
            got_eqs = assigns(body)
            for e in eqs:
                if re.sub(r"\s+", "", e) not in got_eqs:
                    self.errors.append(f"module `{name}`: required equation `assign {e};` not found")
        return body

    def inst(self, body, module, name, conns):
        got = instances(body, module).get(name)
        if got is None:
            self.errors.append(f"instance `{module} {name}` missing")
        elif got != conns:
            self.errors.append(f"`{name}` connections are {got}, spec says {conns}")


# ------------------------------------------------------------------- CSkipA ---

def check_cskipa(src: str) -> tuple[list[str], dict]:
    c = Checker(src)
    c.module("FA", {"sum", "cout", "a", "b", "cin"}, {"w0", "w1", "w2"},
             ["w0 = a ^ b", "sum = w0 ^ cin", "w1 = w0 & cin", "w2 = a & b", "cout = w1 | w2"])
    c.module("SkipLogic", {"cin_next", "a", "b", "cin", "cout"},
             {"p0", "p1", "p2", "p3", "P", "nP", "P1Cout", "P0Cout"},
             [f"p{i} = a[{i}] ^ b[{i}]" for i in range(4)] +
             ["P = p0 & p1 & p2 & p3", "nP = ~P", "P1Cout = P & cin", "P0Cout = nP & cout",
              "cin_next = P1Cout | P0Cout"])
    rca = c.module("RCA4", {"sum", "cout", "a", "b", "cin"})
    if rca is not None:
        if "[3:1]c" not in wire_decls(rca):
            c.errors.append("module `RCA4` must declare `wire [3:1] c` (spec §4)")
        carry = ["cin", "c[1]", "c[2]", "c[3]", "cout"]
        for i in range(4):
            c.inst(rca, "FA", f"fa{i}", {"sum": f"sum[{i}]", "cout": carry[i + 1], "a": f"a[{i}]",
                                         "b": f"b[{i}]", "cin": carry[i]})
    top = c.module("CSkipA16", {"sum", "cout", "a", "b"}, {"block_carry", "ripple_cout"},
                   ["block_carry[0] = 1'b0", "cout = block_carry[4]"])
    if top is not None:
        for k in range(4):
            sl = f"[{4*k+3}:{4*k}]"
            c.inst(top, "RCA4", f"rca{k}", {"sum": f"sum{sl}", "cout": f"ripple_cout[{k}]", "a": f"a{sl}",
                                            "b": f"b{sl}", "cin": f"block_carry[{k}]"})
            c.inst(top, "SkipLogic", f"skip{k}", {"cin_next": f"block_carry[{k+1}]", "a": f"a{sl}",
                                                  "b": f"b{sl}", "cin": f"block_carry[{k}]",
                                                  "cout": f"ripple_cout[{k}]"})
        n_rca, n_skip = len(instances(top, "RCA4")), len(instances(top, "SkipLogic"))
    else:
        n_rca = n_skip = 0
    return c.errors, {"RCA4": n_rca, "SkipLogic": n_skip}


# ---------------------------------------------------------------------- KSA ---

N, LEVELS = 16, 4


def _w(level, bit, kind):
    return f"{kind}[{bit}]" if level == 0 else f"{kind}{level}[{bit}]"


def _most_recent(bit, below):
    for m in range(below, 0, -1):
        if bit >= 2 ** (m - 1):
            return m
    return 0


def check_ksa(src: str) -> tuple[list[str], dict]:
    c = Checker(src)
    c.module("Square", {"G", "P", "Ai", "Bi"}, (), ["G = Ai & Bi", "P = Ai ^ Bi"])
    c.module("BigCircle", {"G", "P", "Gi", "Pi", "GiPrev", "PiPrev"}, {"e"},
             ["e = Pi & GiPrev", "G = Gi | e", "P = Pi & PiPrev"])
    c.module("SmallCircle", {"Ci", "Gi"}, (), ["Ci = Gi"])
    c.module("Triangle", {"Si", "Pi", "CiPrev"}, (), ["Si = Pi ^ CiPrev"])
    top = c.module("KSA16", {"sum", "cout", "a", "b"}, {"cin", "g", "p", "c", "g1", "p1", "g2", "p2",
                                                         "g3", "p3", "g4", "p4"}, ["cout = c[15]"])
    counts = {}
    if top is not None:
        decls = wire_decls(top)
        if "cin=1'b0" not in decls:
            c.errors.append("KSA16 must declare `wire cin = 1'b0;` (spec §3)")
        for k, lo in ((1, 1), (2, 2), (3, 4), (4, 8)):
            if f"[15:{lo}]g{k},p{k}" not in decls:
                c.errors.append(f"KSA16 must declare `wire [15:{lo}] g{k}, p{k};` (spec §5)")
        got = instances(top, "BigCircle")
        exp = {}
        for k in range(1, LEVELS + 1):
            d = 2 ** (k - 1)
            for i in range(d, N):
                up, lo = _most_recent(i, k - 1), _most_recent(i - d, k - 1)
                exp[f"bc{k}_{i}"] = {"G": _w(k, i, "g"), "P": _w(k, i, "p"),
                                     "Gi": _w(up, i, "g"), "Pi": _w(up, i, "p"),
                                     "GiPrev": _w(lo, i - d, "g"), "PiPrev": _w(lo, i - d, "p")}
        for name in sorted(set(got) - set(exp)):
            c.errors.append(f"unexpected BigCircle `{name}`")
        for name, conns in exp.items():
            c.inst(top, "BigCircle", name, conns)
        for i in range(N):
            c.inst(top, "Square", f"sq{i}", {"G": f"g[{i}]", "P": f"p[{i}]", "Ai": f"a[{i}]", "Bi": f"b[{i}]"})
            c.inst(top, "SmallCircle", f"sc{i}", {"Ci": f"c[{i}]", "Gi": _w(_most_recent(i, LEVELS), i, "g")})
            c.inst(top, "Triangle", f"tr{i}", {"Si": f"sum[{i}]", "Pi": f"p[{i}]",
                                              "CiPrev": "cin" if i == 0 else f"c[{i-1}]"})
        counts = {m: len(instances(top, m)) for m in ("Square", "BigCircle", "SmallCircle", "Triangle")}
    return c.errors, counts


CHECKS = {"CSkipA": check_cskipa, "KSA": check_ksa}


def check(arch_name: str, rtl: Path) -> tuple[list[str], dict]:
    return CHECKS[arch_name](Path(rtl).read_text())


def main():
    import json
    arch_dir = Path(sys.argv[1])
    name = json.loads((arch_dir / "arch.json").read_text())["name"]
    rtl = Path(sys.argv[2]) if len(sys.argv) > 2 else arch_dir / "final_adder16.v"
    errors, counts = check(name, rtl)
    print(f"{name} spec-conformance check of {rtl}: instances {counts}")
    if errors:
        print(f"FAILED: {len(errors)} deviation(s) from spec v1")
        print("\n".join("  - " + e for e in errors))
        sys.exit(1)
    print("PASSED: ports, internal wires, leaf equations, instances and every connection match spec v1")


if __name__ == "__main__":
    main()
