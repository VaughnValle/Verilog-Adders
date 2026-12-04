# 16-bit Kogge–Stone Adder (`KSA16`) — natural-language specification

*Drafted with Claude (claude-opus-5-5), 2026-12-04, per course instructions that this material is AI-generated.*
Spec version 1 (first complete version, written before any RTL generation).

## 1. Purpose

`KSA16` adds two **unsigned 16-bit** operands `a` and `b` and produces the 16-bit sum
`sum` and the final carry-out `cout`, so that `{cout, sum}` equals the 17-bit value of
`a + b`. There is no carry-in. The design is purely combinational.

## 2. Architecture that must be preserved

This is a **Kogge–Stone parallel-prefix adder** scaled from the 8-bit source `KSA8`.
It has four stages:

1. **Pre-processing:** one `Square` cell per bit computes the bit generate
   `g[i] = a[i] & b[i]` and the bit propagate `p[i] = a[i] ^ b[i]`.
2. **Prefix tree:** **log₂16 = 4 levels** of `BigCircle` cells. At level k the
   combining distance is `d = 2^(k-1)` (1, 2, 4, 8). Every bit `i ≥ d` gets a node that
   combines its own group with the group of bit `i - d` from the previous level.
3. **Carry extraction:** one `SmallCircle` per bit buffers the final group generate
   `G[i:0]` as the carry `c[i]`.
4. **Post-processing:** one `Triangle` per bit computes the sum bit.

The Kogge–Stone character must be kept: the distances must double each level
(1, 2, 4, 8), every bit `i ≥ d` must have its own node at every level (no sharing of
nodes as in Brent–Kung or Sklansky), and there must be no ripple chain.

## 3. Top-level interface

```verilog
module KSA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
```

| port | direction | width | meaning |
|---|---|---|---|
| `sum` | output | 16 | `sum[i]` = bit i of `a + b` |
| `cout` | output | 1 | carry out of bit 15 (bit 16 of `a + b`) |
| `a` | input | 16 | unsigned operand, `a[0]` is the LSB |
| `b` | input | 16 | unsigned operand, `b[0]` is the LSB |

- Ports are declared in exactly this order: `sum, cout, a, b` (same as the source). The
  testbench connects them by name.
- **Carry-in policy:** no carry-in port, same as the source. Inside `KSA16` there is a
  1-bit wire `cin` that is tied to `1'b0` and used only as the carry into bit 0
  (`sum[0] = p[0] ^ cin`).

## 4. Hierarchy (required modules and instances)

Exactly five modules, all in one file. The four cell names are kept from the source.

| module | instances | role |
|---|---|---|
| `KSA16` | 1 (top) | wiring only |
| `Square` | **16** (one per bit) | `g`, `p` per bit |
| `BigCircle` | **49** (15 + 14 + 12 + 8) | prefix operator ∘ |
| `SmallCircle` | **16** (one per bit) | `c[i]` = final `G[i:0]` |
| `Triangle` | **16** (one per bit) | sum bit |

### 4.1 Cell definitions (port order exactly as in the source)

```verilog
module Square(output G, output P, input Ai, input Bi);
  assign G = Ai & Bi;
  assign P = Ai ^ Bi;
endmodule

module BigCircle(output G, output P, input Gi, input Pi, input GiPrev, input PiPrev);
  wire e;
  assign e = Pi & GiPrev;
  assign G = e | Gi;
  assign P = Pi & PiPrev;
endmodule

module SmallCircle(output Ci, input Gi);
  assign Ci = Gi;
endmodule

module Triangle(output Si, input Pi, input CiPrev);
  assign Si = Pi ^ CiPrev;
endmodule
```

In `BigCircle`, `(Gi, Pi)` is the **upper** group (the one ending at the node's own bit
i) and `(GiPrev, PiPrev)` is the **lower** group (ending at bit `i - d`). These must not
be swapped: `G = Gi | (Pi & GiPrev)` is not symmetric.

## 5. Internal signals of `KSA16`

All of these are `wire`s, indexed by **bit position** (not the source's running node
numbers):

| signal | width | meaning |
|---|---|---|
| `cin` | 1 | `assign cin = 1'b0;` |
| `g`, `p` | `[15:0]` | level 0: outputs of `Square` i, so `g[i] = a[i]&b[i]` and `p[i] = a[i]^b[i]` |
| `G_L1`, `P_L1` | `[15:0]` | level-1 group G/P of bit i (span `i : max(0, i-1)`) |
| `G_L2`, `P_L2` | `[15:0]` | level-2 group G/P of bit i (span `i : max(0, i-3)`) |
| `G_L3`, `P_L3` | `[15:0]` | level-3 group G/P of bit i (span `i : max(0, i-7)`) |
| `G_L4`, `P_L4` | `[15:0]` | level-4 group G/P of bit i (span `i : 0`) |
| `c` | `[15:0]` | `c[i]` = carry **out of** bit i (= carry into bit i+1) = `G[i:0]` |

**Naming change from the source.** The source names nodes with one global counter
(`g1[14:8]`, `g2[20:15]`, `g3[24:21]`). I'm replacing that with one full 16-bit vector
per level, indexed by bit, so that a node's lower input is always "the same vector of
the previous level at `[i - d]`". The source wires a missing node to the most recent
level that computed that bit; here that becomes an explicit pass-through `assign`
(§7).

## 6. Scaling rule (8 → 16 bits)

- Levels go from 3 to **4**. Level 4 (distance 8) is new.
- Nodes per level are `16 - d`: level 1 = **15** (bits 1–15), level 2 = **14**
  (bits 2–15), level 3 = **12** (bits 4–15), level 4 = **8** (bits 8–15). That's
  **49** `BigCircle`s in total (the source has 7 + 6 + 4 = 17).
- `Square`, `SmallCircle`, `Triangle` go from 8 to 16 each.
- `cout` moves from `c[7]` to `c[15]`.
- The level where each bit's carry `G[i:0]` is first complete: bit 0 at level 0 (`g[0]`);
  bit 1 at level 1; bits 2–3 at level 2; bits 4–7 at level 3; **bits 8–15 at level 4**.

## 7. Prefix rule and instantiation

Use `generate for` loops with `genvar i`, `i = 0..15`. Instances are connected **by
name**.

**Level 0 (pre-processing).** Loop label `pre`, one instance per bit:
`Square sq (.G(g[i]), .P(p[i]), .Ai(a[i]), .Bi(b[i]));` → hierarchical name `pre[i].sq`.

**Levels 1–4.** One separate loop per level, labelled `L1`, `L2`, `L3`, `L4`. For level
k with distance `D` (1, 2, 4, 8) and previous-level vectors `Gprev/Pprev` (`g/p` for
level 1, `G_L1/P_L1` for level 2, `G_L2/P_L2` for level 3, `G_L3/P_L3` for level 4),
iteration i does:

- if `i >= D` — a node, named block `node`, so the instance is `Lk[i].node.bc`:
  ```
  BigCircle bc (
    .G     (G_Lk[i]),     .P     (P_Lk[i]),
    .Gi    (Gprev[i]),    .Pi    (Pprev[i]),      // upper group: own bit
    .GiPrev(Gprev[i-D]),  .PiPrev(Pprev[i-D])     // lower group: exactly D bits below
  );
  ```
- else (`i < D`) — a **pass-through**, named block `pass`, no cell:
  `assign G_Lk[i] = Gprev[i]; assign P_Lk[i] = Pprev[i];`

Boolean relation each node implements:
```
G_Lk[i] = Gprev[i] | (Pprev[i] & Gprev[i-D])
P_Lk[i] = Pprev[i] & Pprev[i-D]
```
After level 4, `G_L4[i] = G[i:0]` for every i = 0..15.

Concrete checks for the level-4 nodes: node i (i = 8..15) combines `G_L3[i]`
(span `i : i-7`) with `G_L3[i-8]` (span `i-8 : 0`). For example, node 15 combines
15:8 with 7:0, and node 8 combines 8:1 with 0:0.

**Carry extraction.** Loop label `post`, for i = 0..15:
`SmallCircle sc (.Ci(c[i]), .Gi(G_L4[i]));` → `post[i].sc`.
For i < 8, `G_L4[i]` is the pass-through copy of the level where that bit's carry
was completed (§6), which matches the source's choice of `g[0]`, `g1[8]`, `g2[15]`, … .

## 8. Sum and carry-out

In the same `post` loop:
- for `i == 0`: `Triangle tr (.Si(sum[0]), .Pi(p[0]), .CiPrev(cin));`
- for `i >= 1`: `Triangle tr (.Si(sum[i]), .Pi(p[i]), .CiPrev(c[i-1]));`

The sum of bit i uses the carry **out of bit i-1** (`c[i-1]`), never `c[i]`. `p[i]`
here is the level-0 bit propagate from the `Square`, not a group propagate.

`assign cout = c[15];` (the source uses `buf(cout, c[7])`).

## 9. Implementation constraints

- Verilog-2005, synthesizable, purely combinational, all modules in one file.
- Cells are written **only** with `assign` statements using the bitwise operators
  `&`, `|`, `^`, exactly as in §4.1 (one statement per gate of the source; `buf` becomes
  a plain `assign`). I'm using `assign` instead of the source's gate primitives so that
  Covered reports real line and combinational coverage. The logic is the same gate for
  gate.
- `KSA16` contains only wire declarations, cell instances, the pass-through `assign`s,
  `assign cin = 1'b0;` and `assign cout = c[15];`. No logic operators in the top module.
- All instances use **named** port connections.
- **Forbidden:** arithmetic operators `+`, `-`, `*` on data signals (index arithmetic
  like `i-D` inside selects is fine); `?:`; `always`, `initial`, `reg`, `function`,
  `task`, system tasks, clocks, latches, or any state; any extra module that performs
  addition.
- **Architectural restrictions (no shortcuts):** no `assign {cout, sum} = a + b;` or
  equivalent; no ripple chain `c[i] = g[i] | (p[i] & c[i-1])`; no carry computed any way
  other than the 4-level tree above; no fewer levels and no different distances; no
  sharing of nodes (Brent–Kung / Sklansky); no 2-D wire arrays (use the separate
  per-level vectors named above). Exactly 16 `Square`, 49 `BigCircle`, 16 `SmallCircle`,
  16 `Triangle` instances.

## 10. Verification assumptions

- Every one of the 2³² input pairs is legal. Inputs are always 0/1 (no x/z).
- Expected behaviour: `sum = (a + b) mod 2^16`, `cout = (a + b) >> 16`, with `a` and `b`
  unsigned. (`+` appears only in the golden model.)
- The testbench applies one vector at a time with `#10` settling. The RTL has no delays.
- Expected never-toggling / non-observable nets (to be explained in coverage, not
  chased): `cin` (constant 0). Also the group-propagate outputs of every node whose span
  already reaches bit 0. They are computed but cannot affect `sum` or `cout`: all of
  `P_L4`, and `P_Lk[i]` for `i < 2^k` at levels 1–3, plus the pass-through copies of
  those.
