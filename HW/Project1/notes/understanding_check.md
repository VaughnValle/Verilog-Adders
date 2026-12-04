# Understanding check — answers to study_guide.md §5 (plus the §1.4 / §2.4 traces)

*Drafted with Claude (claude-opus-5-5), 2026-12-04, per course instructions that this material is AI-generated.*

I checked the numbers below with a small bit-level Python model of both 16-bit
structures (same equations as my specs). It agrees with `a + b` on all 13 smoke
vectors and 200,000 random pairs, and I used it to confirm that the Q4 bugs
pass the smoke test.

---

## Q1. Why does `0xFFFF + 0x0001` stress every architecture?

With `a = 0xFFFF` and `b = 0x0001`:

- bit 0 is `1 + 1`, so `g0 = 1`, `p0 = 0`: bit 0 **generates** a carry;
- bits 1–15 are `1 + 0`, so every one of them **propagates** (`p = 1`, `g = 0`).

The carry made at bit 0 has to travel through all 15 propagate bits to reach
bit 15 and `cout`, so this is the longest carry chain a 16-bit adder can have.
The answer is `sum = 0x0000`, `cout = 1`. Every sum bit flips relative to
`a ^ b`, so a carry that stops early anywhere shows up as a wrong sum bit.

**CSkipA16:** the block-propagate signals are `P0 = 0` (bit 0 doesn't
propagate, it generates) and `P1 = P2 = P3 = 1`. So block 0 ripples
internally (bit 0 → bits 1, 2, 3 → `rca_cout[0] = 1`), `skip0` picks the
ripple carry because `P0 = 0`, and then blocks 1, 2 and 3 each take the
**skip** path (`P = 1` picks the incoming block carry). My model gives
`blk_c = {0, 1, 1, 1, 1}`, `cout = 1`. This is the textbook carry-skip case:
ripple in the first block, skip the middle ones.

**KSA16:** bit 15's carry is `G[15:0]`. After level 1 bit 15 covers bits
15:14, after level 2 it covers 15:12, after level 3 it covers 15:8. None of
those spans includes bit 0, which is where the generate is, so
`G_L1[15] = G_L2[15] = G_L3[15] = 0`. Only **level 4** (distance 8,
combining 15:8 with 7:0) brings in bit 0, and `G_L4[15]` becomes 1. That's
why level 4 is the new level that 16 bits needs.

## Q2. In CSkipA, if `P = 1`, why doesn't the mux choice matter? So what is the skip logic for?

`P = 1` means all four bits in the block propagate (`a_i ^ b_i = 1`, so
`g_i = 0`). Each full adder then does `c_{i+1} = g_i | (p_i & c_i) = c_i`, and
the block's ripple carry-out is just the block's carry-in passed through four
stages. Both mux inputs hold the **same value**, so whichever one the mux
picks, the result is the same.

The skip logic exists for **delay**, not function. When `P = 1` the next
block gets its carry from one AND-OR stage straight from the block's carry-in,
without waiting for four FA carry stages to settle. Since `P` depends only on
`a` and `b`, it's ready early, before any carry arrives. The upshot for this
project is that a zero-delay functional simulation can't show the benefit, and
an RTL that leaves the mux out entirely still passes every functional test.
The skip structure has to be checked by reading the RTL (the architecture
audit).

## Q3. In KSA16, how many BigCircles are in level 4, and what does each combine?

Level 4 works at distance 8, so it has a node for every bit `i` with
`i >= 8`: bits 8 through 15, which is **8 BigCircles**. Node `i` combines

- its own level-3 group `(G_L3[i], P_L3[i])`, which covers bits `i : i-7`, with
- the level-3 group of bit `i-8`, `(G_L3[i-8], P_L3[i-8])`, which covers
  bits `i-8 : 0`. Bits 0–7 already reach bit 0 by level 3; bits 0–3 got there
  even earlier and are passed through unchanged.

The result covers `i : 0`, so `G_L4[i] = G[i:0]` is the final carry out of
bit `i`. For example, node 15 combines 15:8 with 7:0, and node 8 combines 8:1
with 0:0.

For reference, the full count is 15 + 14 + 12 + 8 = **49** BigCircles
(levels 1–4), compared with 7 + 6 + 4 = 17 in KSA8.

## Q4. One bug per architecture that **passes** the smoke test

**CSkipA16 — drop one term from a block-propagate AND.** In block 1, I
compute `P = p0 & p1 & p2` and leave out `p3` (bit 7). This bug only fires
when bits 4–6 propagate, bit 7 doesn't, **and** the block's carry-in differs
from its ripple carry-out (which is then `g7`). None of the 13 smoke vectors
does that, so the smoke test passes. The first failing operand pair my model
found is `a = 0x076F`, `b = 0x8712`. Block 1 there has `p[7:4] = 0111` with
`g7 = 0`, so its correct carry-out is 0. Block 0 (`F + 2`) carries into it,
so the buggy `P = 1` selects the carry-in (1), and bits 8 and up come out
wrong. The same bug in any of the four blocks passes the smoke test.

(An even sneakier one is leaving the skip mux out entirely and wiring
`rca_cout[k]` straight to the next block. It passes **every** functional test,
because the function is unchanged. It's an architecture violation, not a
functional bug.)

**KSA16 — wrong predecessor in a prefix node.** Level-4 node 12 uses
`G_L3[3]` (span 3:0) instead of `G_L3[4]` (span 4:0) as its lower input. Now
`c[12]` covers bits 12:5 and 3:0 and never sees bit 4. It's only wrong when
bits 12:5 all propagate and bit 4 is what decides the carry, which the smoke
vectors never set up. My model found `a = 0x457B`, `b = 0x7A91` as a failing
pair. In fact, every off-by-one predecessor error at a level-4 node from bit 9
up passes the smoke test, and so do most of the level 1–3 ones.

## Q5. Why can't coverage tell you the design is correct?

Coverage only records **activity**: a line was evaluated, a net went 0→1 and
1→0, an expression saw certain input combinations. It never compares an output
to the right answer. A wrong circuit can wiggle every wire perfectly. For
example, swap the two data inputs of a CSkipA skip mux: `P` still toggles,
`cin_next` still toggles, and coverage looks identical, yet most vectors with
`P = 0` give a wrong sum. Only a reference (the Python golden model) can say
whether the output is right. Coverage is about test quality; the golden model
is about correctness. Also, 100% coverage on an adder doesn't mean all 2³²
input pairs were tried, only that each structure moved at least once.

---

## Trace practice (§1.4 and §2.4)

### CSkipA8: `a = 0x00FF`, `b = 0x0001` (8-bit view: `0xFF + 0x01`)

- `p = a ^ b = 1111_1110`, `g = a & b = 0000_0001`.
- **Block 0 (bits 3:0):** `p = 1110`, so `P = 0`. Inside `rca0`, `fa0` has
  `a[0] = b[0] = 1`, so `w2 = 1` and `c[1] = 1`. Bits 1–3 propagate, so
  `c[2] = c[3] = cout0 = 1`. `skip0`: `P = 0`, so `nP = 1`, `P0Cout = cout0 = 1`,
  `P1Cout = 0`, giving `e = 1`.
- **Block 1 (bits 7:4):** `a = F`, `b = 0`, so `p = 1111` and `P = 1`.
  `skip1`: `P1Cout = P & e = 1`, `P0Cout = 0`, giving `cout = 1`. (`rca1` also
  ripples `e` through and gets `cout1 = 1`, the same value, as Q2 says.)
- **Path `a[0]` → `cout`:** `a[0]` → `rca0.fa0.w2` → `rca0.c[1]` → … →
  `cout0` → `skip0.P0Cout` → `e` → `skip1.P1Cout` → `cout`.
  Result: `sum = 0x00`, `cout = 1`.

### CSkipA8: `a = 0x0F`, `b = 0xF1`

- `p = 0x0F ^ 0xF1 = 1111_1110`, `g = 0x0F & 0xF1 = 0000_0001`. These are
  **exactly the same p/g as the previous trace**, so every internal carry
  signal is identical: `P(block0) = 0`, `e = cout0 = 1`, `P(block1) = 1`,
  `cout = e = 1`, `sum = 0x00`. Different operands, same carry behaviour. The
  carry network only ever looks at p and g.

### KSA8: how `c[5]` is formed

`c[5] = g3[22]`, which is `BigCircle(g2[18], g1[8])`.
`g2[18]` is level 2 at bit 5, covering bits 5:2. `g1[8]` is level 1 at bit 1,
covering bits 1:0. Together they cover 5:0, so `c[5] = G[5:0]` (carry out of
bit 5).

### KSA8: `0x00FF + 0x0001`, when does bit 7 learn about bit 0?

`g = 0000_0001`, `p = 1111_1110`. Bit 7's span is 7:6 after level 1 and 7:4
after level 2; neither includes bit 0, so `g1[14] = g2[20] = 0`. At **level
3** (`g3[24]` = BigCircle(`g2[20]`, `g2[16]`), covering 7:4 with 3:0) bit 7
finally reaches bit 0, and `g3[24] = 1`. So `c[7] = cout = 1` and
`sum = 0x00`.
