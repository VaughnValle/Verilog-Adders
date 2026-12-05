"""Architecture-specific functional coverage (stimulus-level), added because Covered's structural
metrics saturate on CSkipA16 at the first iteration while bug-revealing situations stay untested.

Model `cskipa_nearskip` (two bin groups, computed from the operands with an independent bit-level
model of the carry-skip block behaviour; it does not read the RTL):

  mux_cross  : per block k, every reachable (P_k, block_carry[k], ripple_cout[k]) combination.
               Blocks 1-3: 6 bins each (P=1 forces ripple_cout == carry-in). Block 0: 3 bins (carry-in is 0).
  near_skip  : per block k and bit position j, "bit j is the ONLY bit of block k that does not
               propagate, and the block's carry-in differs from its ripple carry-out".
               4 blocks x 4 positions = 16 bins. This is exactly the condition under which a
               block-propagate AND that is missing the term for bit j selects the wrong carry
               (the 'dropped P term' mistake from the CSkipA analysis, section 9).

Usage:  python3 scripts/funccov.py <ARCH_DIR> <patterns.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _blocks(a: int, b: int):
    """Per-block (P, carry_in, ripple_cout, propagate_mask) for a 16-bit carry-skip adder."""
    bc, out = 0, []
    for k in range(4):
        sa, sb = (a >> 4 * k) & 0xF, (b >> 4 * k) & 0xF
        pmask = sa ^ sb
        P = int(pmask == 0xF)
        c = bc
        for i in range(4):
            ai, bi = (sa >> i) & 1, (sb >> i) & 1
            c = (ai & bi) | ((ai ^ bi) & c)
        out.append((P, bc, c, pmask))
        bc = (P & bc) | ((1 - P) & c)
    return out


def _mux_bins():
    bins = []
    for k in range(4):
        combos = [(1, 0, 0), (0, 0, 0), (0, 0, 1)] if k == 0 else \
                 [(1, 0, 0), (1, 1, 1), (0, 0, 0), (0, 0, 1), (0, 1, 0), (0, 1, 1)]
        bins += [("mux_cross", k, c) for c in combos]
    return bins


def _near_bins():
    return [("near_skip", k, j) for k in range(4) for j in range(4)]


def describe(bin_) -> str:
    kind, k, x = bin_
    lo, hi = 4 * k, 4 * k + 3
    if kind == "mux_cross":
        P, cin, rc = x
        return (f"block {k} (bits {hi}:{lo}): P={P}, block_carry[{k}]={cin}, ripple_cout[{k}]={rc}")
    others = [lo + i for i in range(4) if i != x]
    return (f"near-skip block {k} (bits {hi}:{lo}): bit {lo + x} must be the ONLY non-propagating bit "
            f"(a[{lo + x}] == b[{lo + x}]) while bits {others} propagate (a != b there), AND block {k}'s "
            f"carry-in block_carry[{k}] must differ from its ripple carry-out ripple_cout[{k}]")


def cskipa_nearskip(patterns: list[dict]) -> dict:
    hit = set()
    for p in patterns:
        for k, (P, cin, rc, pmask) in enumerate(_blocks(p["a"], p["b"])):
            hit.add(("mux_cross", k, (P, cin, rc)))
            if bin(pmask).count("1") == 3 and cin != rc:
                j = next(i for i in range(4) if not (pmask >> i) & 1)
                hit.add(("near_skip", k, j))
    groups = {}
    for name, bins in (("mux_cross", _mux_bins()), ("near_skip", _near_bins())):
        h = [b for b in bins if b in hit]
        groups[name] = {"hit": len(h), "total": len(bins),
                        "percent": round(100 * len(h) / len(bins), 2),
                        "missing": [describe(b) for b in bins if b not in hit]}
    return groups


MODELS = {"cskipa_nearskip": cskipa_nearskip}


def digest(groups: dict) -> str:
    return "\n".join(f"FUNC   {m}" for g in groups.values() for m in g["missing"])


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common import load_arch, load_patterns
    arch = load_arch(sys.argv[1])
    model = json.loads((arch.dir / "arch.json").read_text())["functional_coverage"]
    g = MODELS[model](load_patterns(Path(sys.argv[2]), arch))
    for name, v in g.items():
        print(f"{name}: {v['hit']}/{v['total']} ({v['percent']}%)")
    print(digest(g))
