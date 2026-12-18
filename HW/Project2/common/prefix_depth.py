#!/usr/bin/env python3
"""Measure the prefix network of a KSA-family candidate from its RTL wiring:
number of prefix-operator cells and the longest chain of prefix cells (prefix depth).
Kogge-Stone for 16 bits: 49 cells, depth 4. Brent-Kung: 26 cells, depth 7. Sklansky: 32, depth 4.
    python3 common/prefix_depth.py <candidate.v> ...
"""
import re
import sys
from functools import lru_cache

PREFIX = re.compile(r"circle|prefix|black|gray|grey", re.I)


def analyse(path):
    code = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", " ", open(path).read(), flags=re.S))
    mods = {m.group(1): m.group(2) for m in re.finditer(r"\bmodule\s+(\w+)\s*(?:#\s*\(.*?\))?\s*\((.*?)\)\s*;", code, re.S)}
    outs = {}
    for name, hdr in mods.items():
        o, cur = set(), None
        for tok in re.split(r",", hdr):
            t = tok.strip()
            if re.match(r"(input|output)\b", t):
                cur = t.split()[0]
            n = re.findall(r"[A-Za-z_]\w*", re.sub(r"\[[^\]]*\]", "", t))
            if n and cur == "output":
                o.add(n[-1])
        outs[name] = o
    cells = []
    for m in re.finditer(r"\b(\w+)\s+(\w+)\s*\((.*?)\)\s*;", code, re.S):
        mod, inst, body = m.groups()
        if mod in mods and PREFIX.search(mod) and not re.search(r"small", mod, re.I):
            conns = dict((p, re.sub(r"\s+", "", v)) for p, v in re.findall(r"\.(\w+)\s*\(([^()]*)\)", body))
            cells.append((inst, {v for p, v in conns.items() if p in outs[mod]},
                          {v for p, v in conns.items() if p not in outs[mod]}))
    drv = {net: i for i, (_, o, _) in enumerate(cells) for net in o}

    @lru_cache(None)
    def depth(i):
        return 1 + max([depth(drv[n]) for n in cells[i][2] if n in drv] or [0])
    return len(cells), max((depth(i) for i in range(len(cells))), default=0)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        n, d = analyse(p)
        print(f"{p}: {n} prefix cells, prefix depth {d}")
