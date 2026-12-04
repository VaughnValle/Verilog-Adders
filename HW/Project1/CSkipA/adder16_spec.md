# 16-bit Carry Skip Adder (`CSkipA16`) — natural-language specification

*Drafted with Claude (claude-opus-5-5), 2026-12-04, per course instructions that this material is AI-generated.*
Spec version 1 (first complete version, written before any RTL generation).

## 1. Purpose

`CSkipA16` adds two **unsigned 16-bit** operands `a` and `b` and produces the 16-bit sum
`sum` and the final carry-out `cout`, so that `{cout, sum}` equals the 17-bit value of
`a + b`. There is no carry-in. The design is purely combinational.

## 2. Architecture that must be preserved

This is a **carry-skip adder** scaled from the 8-bit source `CSkipA8`. The word is split
into **four 4-bit blocks**. Each block has:

- one **4-bit ripple-carry adder** (`RCA4`, made of four chained full adders) that
  produces the block's four sum bits and its ripple carry-out, and
- one **skip unit** (`SkipLogic`) that computes the block-propagate signal
  `P = p0 & p1 & p2 & p3` from the block's operand bits and uses it as the select of a
  2:1 carry multiplexer: if `P = 1`, the carry handed to the next block is the carry that
  **entered** this block (skip path); if `P = 0`, it is this block's **ripple carry-out**.

The carry handed from block to block always passes through a `SkipLogic`. A block's
ripple carry-out must never be connected directly to the next block. The sum bits come
only from the `RCA4` blocks.

## 3. Top-level interface

```verilog
module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
```

| port | direction | width | meaning |
|---|---|---|---|
| `sum` | output | 16 | `sum[i]` = bit i of `a + b` |
| `cout` | output | 1 | carry out of bit 15 (bit 16 of `a + b`) |
| `a` | input | 16 | unsigned operand, `a[0]` is the LSB |
| `b` | input | 16 | unsigned operand, `b[0]` is the LSB |

- Ports are declared in exactly this order: `sum, cout, a, b` (same order as the source).
  The testbench connects them by name.
- **Carry-in policy:** no carry-in port, same as the source. The carry into block 0 is the
  constant `1'b0`.

## 4. Hierarchy (required modules and instances)

Exactly four modules, all in one file:

| module | instances in the whole design | role |
|---|---|---|
| `CSkipA16` | 1 (top) | 4 blocks, each one `RCA4` + one `SkipLogic` |
| `RCA4` | **4** | 4-bit ripple-carry block with carry-in |
| `SkipLogic` | **4** | block propagate + 2:1 carry mux |
| `FA` | **16** (4 inside each `RCA4`) | 1-bit full adder |

### 4.1 `FA`

```verilog
module FA(output sum, output cout, input a, input b, input cin);
```
Internal wires `w0, w1, w2` (1 bit each), exactly these five continuous assignments:
```
assign w0   = a ^ b;      // bit propagate
assign sum  = w0 ^ cin;
assign w1   = w0 & cin;   // incoming carry passed through
assign w2   = a & b;      // bit generate
assign cout = w1 | w2;
```

### 4.2 `RCA4`

```verilog
module RCA4(output [3:0] sum, output cout, input [3:0] a, input [3:0] b, input cin);
```
Internal wire `c[3:1]` (`c[i]` = carry into bit i of the block). Four explicitly named
`FA` instances `fa0, fa1, fa2, fa3`, connected by name:

| instance | `.a` | `.b` | `.cin` | `.sum` | `.cout` |
|---|---|---|---|---|---|
| `fa0` | `a[0]` | `b[0]` | `cin` | `sum[0]` | `c[1]` |
| `fa1` | `a[1]` | `b[1]` | `c[1]` | `sum[1]` | `c[2]` |
| `fa2` | `a[2]` | `b[2]` | `c[2]` | `sum[2]` | `c[3]` |
| `fa3` | `a[3]` | `b[3]` | `c[3]` | `sum[3]` | `cout` |

(The source writes `fa1`/`fa2` as an instance array `fa[2:1]`. Here they are written as
two named instances instead. The structure is the same; only the instance names differ.)

### 4.3 `SkipLogic`

```verilog
module SkipLogic(output cin_next, input [3:0] a, input [3:0] b, input cin, input cout);
```
- `a`, `b`: the **same** 4-bit operand slices that drive the matching `RCA4`.
- `cin`: the carry that entered this block (the same signal as the matching `RCA4.cin`).
- `cout`: the matching `RCA4`'s ripple carry-out.

Internal wires (1 bit each): `p0, p1, p2, p3, P, nP, P1Cout, P0Cout`. Exactly these
assignments:
```
assign p0 = a[0] ^ b[0];
assign p1 = a[1] ^ b[1];
assign p2 = a[2] ^ b[2];
assign p3 = a[3] ^ b[3];
assign P      = p0 & p1 & p2 & p3;   // block propagate: all four terms required
assign nP     = ~P;
assign P1Cout = P  & cin;            // skip path
assign P0Cout = nP & cout;           // ripple path
assign cin_next = P1Cout | P0Cout;
```
`SkipLogic` recomputes `p0..p3` itself rather than taking them from the FAs, as the
source does. The source's unused `wire e` in this module is **not** carried over.

## 5. Internal signals of `CSkipA16`

| signal | width | definition |
|---|---|---|
| `blk_c` | `[4:0]` | `blk_c[k]` = carry **into** block k. `blk_c[0] = 1'b0`. `blk_c[k+1]` = `cin_next` of block k's `SkipLogic`. `blk_c[4]` is the final carry. |
| `rca_cout` | `[3:0]` | `rca_cout[k]` = ripple carry-out of block k's `RCA4` (input to block k's `SkipLogic` only) |

`blk_c` replaces the source's `e`. `rca_cout` replaces the source's `cout0`/`cout1`.

## 6. Scaling rule (8 → 16 bits)

- Block size stays **4**. `FA`, `RCA4` and `SkipLogic` are the same as in the source
  (apart from the leaf-cell style in §9 and the two changes noted in §4.2 and §4.3).
- The number of blocks goes from 2 to **16 / 4 = 4**. Block k (k = 0, 1, 2, 3) covers bits
  `[4k+3 : 4k]`: block 0 = bits 3:0, block 1 = 7:4, block 2 = 11:8, block 3 = 15:12.
- The single inter-block wire `e` becomes the carry vector `blk_c[4:0]`. The 8-bit design
  had one skip-able middle boundary; the 16-bit design has three inter-block carries
  (`blk_c[1..3]`) plus the final carry `blk_c[4]`.
- **Block 0 keeps its `SkipLogic`** even though its carry-in is the constant 0 (which
  makes its skip path always 0). I'm keeping it to stay faithful to the source, where
  `skip0` exists with `cin = 1'b0`, and so that all four blocks are identical and can be
  generated by one loop. This adds a little redundant logic, and `blk[0].skip.cin` and
  `blk[0].skip.P1Cout` can never toggle (expected, explained in coverage).

## 7. Block equations and instantiation

Use **one** `generate for` loop, `genvar k`, `k = 0..3`, with the block label `blk`
(instances are named `blk[k].rca` and `blk[k].skip`). Inside iteration k, connect by
name:

```
RCA4 rca (
  .sum (sum[4*k+3 : 4*k]),
  .cout(rca_cout[k]),
  .a   (a[4*k+3 : 4*k]),
  .b   (b[4*k+3 : 4*k]),
  .cin (blk_c[k])
);
SkipLogic skip (
  .cin_next(blk_c[k+1]),
  .a       (a[4*k+3 : 4*k]),    // same slice as rca
  .b       (b[4*k+3 : 4*k]),    // same slice as rca
  .cin     (blk_c[k]),          // same carry that enters rca
  .cout    (rca_cout[k])
);
```

Outside the loop: `assign blk_c[0] = 1'b0;`

The required Boolean relation per block k is:
```
P_k          = (a[4k]^b[4k]) & (a[4k+1]^b[4k+1]) & (a[4k+2]^b[4k+2]) & (a[4k+3]^b[4k+3])
blk_c[k+1]   = (P_k & blk_c[k]) | (~P_k & rca_cout[k])
```

Index checks the RTL must satisfy:
- Each of the 16 bit positions belongs to exactly one block. The four slices together
  cover bits 0–15 with no overlap and no gap.
- A block's `RCA4` and `SkipLogic` always get the **same** slice and the **same**
  carry-in `blk_c[k]`.
- `blk_c[k+1]` is driven **only** by block k's `SkipLogic`, never by `rca_cout[k]`.

## 8. Sum and carry-out

- `sum[4k+3 : 4k]` is driven only by block k's `RCA4` `.sum` port. No other logic drives
  sum bits.
- `assign cout = blk_c[4];`, so the final carry is the output of the **last**
  `SkipLogic` (`blk[3].skip`), not `rca_cout[3]`. (Same rule as the source, where `cout`
  comes from `skip1`.)

## 9. Implementation constraints

- Verilog-2005, synthesizable, purely combinational, all modules in one file.
- Leaf logic (`FA`, `SkipLogic`) is written **only** with `assign` statements using the
  bitwise operators `&`, `|`, `^`, `~`, one statement per gate of the source, keeping the
  internal wire names listed above. I'm using `assign` instead of the source's gate
  primitives so that Covered reports real line and combinational coverage (with gate
  primitives both read as 0/0). The logic is the same gate for gate.
- `RCA4` and `CSkipA16` contain only wire declarations, module instances, and the two
  constant/alias `assign`s above (`blk_c[0]` and `cout`).
- All module instances use **named** port connections (`.port(signal)`).
- **Forbidden:** the arithmetic operators `+`, `-`, `*` on data signals (index
  arithmetic like `4*k+3` inside part-selects is fine); the conditional operator `?:`
  (the skip mux must be the AND/OR/NOT form above); `always`, `initial`, `reg`,
  `function`, `task`, system tasks, clocks, latches, or any state; reduction operators or
  loops that replace the explicit `p0 & p1 & p2 & p3`; any extra module that performs the
  addition.
- **Architectural restrictions (no shortcuts):** no `assign {cout, sum} = a + b;` or
  equivalent; no single 16-bit ripple chain of 16 FAs without blocks; no skipping the
  `SkipLogic` mux between blocks; no carry-select style duplicate RCAs; no carry-lookahead
  or prefix logic. Exactly 4 `RCA4`, 4 `SkipLogic`, 16 `FA` instances.

## 10. Verification assumptions

- Every one of the 2³² input pairs `(a, b)` is legal. Inputs are always 0/1 (no x/z).
- Expected behaviour: `sum = (a + b) mod 2^16`, `cout = (a + b) >> 16`, with `a` and `b`
  treated as unsigned. (`+` is only used in the golden model, never in the DUT.)
- The testbench applies one vector at a time and waits `#10` for the logic to settle. No
  delays are modelled in the RTL, so the skip only affects structure in simulation, not
  timing.
- Signals tied to constants (`blk_c[0]`, `blk[0].skip.cin`, `blk[0].skip.P1Cout`) are
  expected never to toggle.
