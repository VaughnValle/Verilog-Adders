"""Golden (reference) model for both 16-bit adders.

Shared by CSkipA and KSA because both top-level interfaces are identical:
unsigned a, b (WIDTH bits), no carry-in, outputs sum (WIDTH bits) and cout.
The `cin` argument exists only for the validation tests / future use and defaults to 0.

Validated by test_golden_model.py.
"""
from __future__ import annotations

WIDTH = 16


def golden(a: int, b: int, width: int = WIDTH, cin: int = 0) -> tuple[int, int]:
    """Return (sum, cout) of the unsigned addition a + b + cin truncated to `width` bits."""
    mask = (1 << width) - 1
    if not (0 <= a <= mask and 0 <= b <= mask and cin in (0, 1)):
        raise ValueError(f"operand out of range for {width}-bit adder: a={a!r} b={b!r} cin={cin!r}")
    result = a + b + cin
    return result & mask, (result >> width) & 1


if __name__ == "__main__":
    import sys
    a, b = (int(x, 0) for x in sys.argv[1:3])
    s, c = golden(a, b)
    print(f"sum=0x{s:04X} cout={c}")
