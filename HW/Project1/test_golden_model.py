"""Validate golden_model.py independently of Python's `+`.

1. Known-answer vectors worked out by hand.
2. Cross-check against a bit-serial full-adder model built only from & | ^
   (the textbook definition: s_i = a_i ^ b_i ^ c_i, c_{i+1} = a_i b_i | c_i (a_i ^ b_i)).
3. Exhaustive check at 8 bits (all 131,072 (a, b, cin) combinations), random check at 16 bits.
4. Range checking rejects out-of-width operands.

Run:  python3 test_golden_model.py
"""
import random

from golden_model import golden


def ripple_reference(a: int, b: int, width: int, cin: int = 0):
    c, s = cin, 0
    for i in range(width):
        ai, bi = (a >> i) & 1, (b >> i) & 1
        s |= (ai ^ bi ^ c) << i
        c = (ai & bi) | (c & (ai ^ bi))
    return s, c


KNOWN = [  # (a, b, expected_sum, expected_cout) for 16 bits -- computed by hand
    (0x0000, 0x0000, 0x0000, 0),
    (0xFFFF, 0x0001, 0x0000, 1),   # full propagation LSB -> MSB
    (0xFFFF, 0xFFFF, 0xFFFE, 1),
    (0x8000, 0x8000, 0x0000, 1),   # MSB generate only
    (0xAAAA, 0x5555, 0xFFFF, 0),   # every bit propagates, no carry anywhere
    (0x00FF, 0x0001, 0x0100, 0),   # carry crosses the byte boundary
    (0x0FFF, 0x0001, 0x1000, 0),
    (0x1234, 0x4321, 0x5555, 0),
]


def main():
    for a, b, s, c in KNOWN:
        assert golden(a, b) == (s, c), (hex(a), hex(b), golden(a, b))
    print(f"known-answer vectors: {len(KNOWN)} passed")

    n = 0
    for cin in (0, 1):
        for a in range(256):
            for b in range(256):
                assert golden(a, b, 8, cin) == ripple_reference(a, b, 8, cin), (a, b, cin)
                n += 1
    print(f"exhaustive 8-bit cross-check vs bit-serial model: {n} passed")

    rng = random.Random(7)
    for _ in range(200_000):
        a, b = rng.getrandbits(16), rng.getrandbits(16)
        assert golden(a, b) == ripple_reference(a, b, 16), (a, b)
    print("random 16-bit cross-check: 200000 passed")

    for bad in ((0x10000, 0), (-1, 0), (0, 0x1FFFF)):
        try:
            golden(*bad)
        except ValueError:
            continue
        raise AssertionError(f"out-of-range operands accepted: {bad}")
    print("range checks: passed")
    print("GOLDEN MODEL VALIDATED")


if __name__ == "__main__":
    main()
