"""Parse Covered summary/detail reports into structured metrics and uncovered targets."""
from __future__ import annotations

import re
from pathlib import Path

SECTIONS = {
    "LINE COVERAGE RESULTS": "line",
    "TOGGLE COVERAGE RESULTS": "toggle",
    "COMBINATIONAL LOGIC COVERAGE RESULTS": "comb",
}
TRIPLE = r"(\d+)/\s*(\d+)/\s*(\d+)"


def _section_of(line: str):
    for k, v in SECTIONS.items():
        if k in line:
            return v
    return None


def _metric(hit: int, total: int) -> dict:
    # A metric with zero coverable items is NOT 100% -- report it as not applicable.
    return {"hit": hit, "total": total,
            "percent": round(100.0 * hit / total, 2) if total else None}


def parse_summary(text: str) -> dict:
    sec, out = None, {}
    for line in text.splitlines():
        s = _section_of(line)
        if s:
            sec = s
            continue
        if sec and line.strip().startswith("Accumulated"):
            t = re.findall(TRIPLE, line)
            if sec == "toggle" and len(t) >= 2:
                out["toggle_0to1"] = _metric(int(t[0][0]), int(t[0][2]))
                out["toggle_1to0"] = _metric(int(t[1][0]), int(t[1][2]))
            elif t:
                out[sec] = _metric(int(t[0][0]), int(t[0][2]))
    return out


def _missing_bits(lit: str) -> list[int]:
    """`8'hfa` -> bit indices whose toggle was NOT observed (0 bits in the mask)."""
    m = re.match(r"(\d+)'h([0-9a-fA-FxXzZ]+)", lit)
    if not m:
        return []
    w, v = int(m.group(1)), int(m.group(2).replace("x", "0").replace("z", "0"), 16)
    return [i for i in range(w) if not (v >> i) & 1]


def parse_detail(text: str) -> dict:
    """Return {"toggle": [...], "comb": [...], "line": [...]} uncovered targets (instance-level)."""
    sec, inst, mod = None, None, None
    tog, comb, lines = [], [], []
    cur_sig, cur_expr, cur_line_no, pending = None, None, None, None
    rows = text.splitlines()
    i = 0
    while i < len(rows):
        line = rows[i]
        s = _section_of(line)
        if s:
            sec = s
            i += 1
            continue
        m = re.search(r"Module: (\S+), File: (\S+), Instance: (\S+)", line)
        if m:
            mod, inst = m.group(1), m.group(3)
            i += 1
            continue
        if sec == "toggle" and inst:
            m1 = re.match(r"\s{6}(\S+)\s+0->1: (\S+)", line)
            m2 = re.match(r"\s{6}\.+\s+1->0: (\S+)", line)
            if m1 and not line.strip().startswith("Signal"):
                cur_sig = {"instance": inst, "module": mod, "signal": m1.group(1),
                           "never_rose_bits": _missing_bits(m1.group(2))}
            elif m2 and cur_sig:
                cur_sig["never_fell_bits"] = _missing_bits(m2.group(1))
                tog.append(cur_sig)
                cur_sig = None
        elif sec == "comb" and inst:
            me = re.match(r"\s+(\d+):\s+(.*\S)\s*$", line)
            if me and not line.strip().startswith("="):
                cur_line_no, cur_expr = int(me.group(1)), re.sub(r"\s+", " ", me.group(2))
            mx = re.match(r"\s+Expression (\d+)\s+\((\d+)/(\d+)\)", line)
            if mx:
                pending = {"instance": inst, "module": mod, "line": cur_line_no, "expr": cur_expr,
                           "subexpr": int(mx.group(1)), "hit": int(mx.group(2)), "total": int(mx.group(3))}
            # column header row like  =00=|=01=|=10=|=11=   followed by the '*' row
            if pending and re.match(r"^\s*=.*=\s*$", line) and "=" in line:
                hdr = line
                star = rows[i + 1] if i + 1 < len(rows) else ""
                cells = [(mm.start(), mm.end(), mm.group(1)) for mm in re.finditer(r"=([^=|]*)=", hdr)]
                missed = [lab for (a, b, lab) in cells if "*" in star[a:b]]
                ops = rows[i - 2].strip() if i >= 2 else ""
                pending["operator_row"] = ops
                pending["columns"] = [c[2] for c in cells]
                pending["missed"] = missed
                comb.append(pending)
                pending = None
        elif sec == "line" and inst:
            ml = re.match(r"\s+(\d+):\s+(.*\S)", line)
            if ml:
                lines.append({"instance": inst, "module": mod, "line": int(ml.group(1)),
                              "code": ml.group(2)})
        i += 1
    return {"toggle": tog, "comb": comb, "line": lines}


def declared_lsbs(rtl_src: str) -> dict[tuple[str, str], int]:
    """(module, signal) -> LSB index of its declared range, e.g. `wire [14:8] g1` -> 8.

    Covered reports toggle bits as offsets from the LSB; this lets us print real indices.
    """
    code = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", " ", rtl_src, flags=re.S))
    out = {}
    for m in re.finditer(r"\bmodule\s+(\w+)(.*?)\bendmodule\b", code, re.S):
        mod, body = m.group(1), m.group(2)
        for d in re.finditer(r"\b(?:wire|reg|input|output|inout)\b\s*(?:wire|reg)?\s*"
                             r"\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*([^;()]*)", body):
            lsb = min(int(d.group(1)), int(d.group(2)))
            for name in re.findall(r"\b([A-Za-z_]\w*)\b", d.group(3).split("=")[0]):
                if name not in ("wire", "reg", "input", "output", "inout"):
                    out[(mod, name)] = lsb
    return out


def condense(targets: dict, limit: int = 160, lsbs: dict | None = None) -> str:
    """Human/LLM-readable digest of uncovered targets (toggle bits as declared indices)."""
    out = []
    lsbs = lsbs or {}
    for t in targets["toggle"]:
        off = lsbs.get((t["module"], t["signal"]), 0)
        bits = lambda L: ",".join(str(b + off) for b in L) if L else "-"
        if t["never_rose_bits"] or t.get("never_fell_bits"):
            out.append(f"TOGGLE {t['instance']}.{t['signal']}: never 0->1 bits [{bits(t['never_rose_bits'])}], "
                       f"never 1->0 bits [{bits(t.get('never_fell_bits', []))}]")
    for c in targets["comb"]:
        out.append(f"COMB   {c['instance']} line {c['line']}: `{c['expr']}` sub{c['subexpr']} "
                   f"({c['hit']}/{c['total']}) missed input combos {c['missed']} of {c['columns']}")
    for l in targets["line"]:
        out.append(f"LINE   {l['instance']} line {l['line']}: {l['code']}")
    if len(out) > limit:
        out = out[:limit] + [f"... ({len(out) - limit} more targets omitted)"]
    return "\n".join(out)


if __name__ == "__main__":
    import json, sys
    print(json.dumps(parse_summary(Path(sys.argv[1]).read_text()), indent=2))
    if len(sys.argv) > 2:
        print(condense(parse_detail(Path(sys.argv[2]).read_text())))
