# Source architecture analysis — Carry Skip Adder (CSkipA8)

*Drafted with Claude (claude-opus-5-5), 2026-12-04, per course instructions that this material is AI-generated.*

## 1. Selected architecture and source files

- **Architecture:** Carry Skip Adder (CSkipA), 8 bits, built from two 4-bit blocks.
- **Source file:** `Carry Skip Adder/CSkipA8.v` in the Verilog-Adders repository. It is the
  only file and holds all four modules. There are no `parameter`s anywhere, and every
  width is hard-coded.
- **Description style:** fully structural gate-level Verilog. The leaf logic uses gate
  primitives (`xor`, `and`, `or`, `not`); there are no `assign`, `always`, `+`, or
  `generate` constructs.

## 2. Modules, ports, and internal signals

### `FA` — 1-bit full adder
`module FA(output sum, cout, input a, b, cin);`

| signal | dir | width | meaning |
|---|---|---|---|
| `sum` | out | 1 | `a ^ b ^ cin` |
| `cout` | out | 1 | carry out |
| `a`, `b` | in | 1 | operand bits |
| `cin` | in | 1 | carry in |
| `w0` | wire | 1 | `a ^ b`, the bit's **propagate** |
| `w1` | wire | 1 | `w0 & cin`, carry passed through from below |
| `w2` | wire | 1 | `a & b`, the bit's **generate** |

Gates: `xor(w0,a,b)`, `xor(sum,w0,cin)`, `and(w1,w0,cin)`, `and(w2,a,b)`,
`or(cout,w1,w2)`. So `cout = g | (p & cin)`, the standard carry recurrence.

### `RCA4` — 4-bit ripple-carry block with carry-in
`module RCA4(output [3:0] sum, output cout, input [3:0] a, b, input cin);`

| signal | dir | width | meaning |
|---|---|---|---|
| `sum` | out | 4 | block sum |
| `cout` | out | 1 | ripple carry out of bit 3 of the block |
| `a`, `b` | in | 4 | block operand slices |
| `cin` | in | 1 | carry into bit 0 of the block |
| `c[3:1]` | wire | 3 | internal ripple carries; `c[i]` = carry into bit `i` |

Instances: `fa0` (bit 0, `cin` → `c[1]`); `fa[2:1]`, an **instance array** of two FAs
(bits 1–2, carries `c[2:1]` → `c[3:2]`); `fa3` (bit 3, `c[3]` → `cout`). That makes
4 FAs chained bit 0 → bit 3.

### `SkipLogic` — block-propagate detector + 2:1 carry mux
`module SkipLogic(output cin_next, input [3:0] a, b, input cin, cout);`

| signal | dir | width | meaning |
|---|---|---|---|
| `cin_next` | out | 1 | carry handed to the next block |
| `a`, `b` | in | 4 | the **same** 4-bit slices that feed the matching `RCA4` |
| `cin` | in | 1 | carry that entered this block |
| `cout` | in | 1 | this block's ripple carry out (from its `RCA4`) |
| `p0..p3` | wire | 1 each | per-bit propagate `a[i] ^ b[i]`, recomputed here |
| `P` | wire | 1 | block propagate `p0 & p1 & p2 & p3` (4-input AND) |
| `nP` | wire | 1 | `~P` |
| `P1Cout` | wire | 1 | `P & cin`, the skip path |
| `P0Cout` | wire | 1 | `nP & cout`, the ripple path |
| `e` | wire | 1 | **declared but never used** (dead declaration) |

`cin_next = (P & cin) | (~P & cout)`: a 2:1 mux built from AND/OR/NOT, with `P` as the
select.

### `CSkipA8` — top level
`module CSkipA8(output [7:0] sum, output cout, input [7:0] a, b);`

| signal | dir | width | meaning |
|---|---|---|---|
| `sum` | out | 8 | result |
| `cout` | out | 1 | final carry, driven by the **last SkipLogic** |
| `a`, `b` | in | 8 | unsigned operands |
| `cout0` | wire | 1 | ripple carry out of block 0 (`rca0.cout`) |
| `cout1` | wire | 1 | ripple carry out of block 1 (`rca1.cout`) |
| `e` | wire | 1 | carry from block 0 into block 1 (output of `skip0`) |

**There is no carry-in port.** Block 0's carry-in is the constant `1'b0`, which goes to
both `rca0.cin` and `skip0.cin`.

## 3. Hierarchy

```
CSkipA8
├── rca0 : RCA4      (bits 3:0, cin = 1'b0)
│   ├── fa0 : FA
│   ├── fa[1], fa[2] : FA   (instance array)
│   └── fa3 : FA
├── rca1 : RCA4      (bits 7:4, cin = e)
│   └── (same 4 FAs)
├── skip0 : SkipLogic (a[3:0], b[3:0], cin = 1'b0, cout = cout0) → e
└── skip1 : SkipLogic (a[7:4], b[7:4], cin = e,   cout = cout1) → cout
```

Totals: 1 top, 2 `RCA4`, 8 `FA`, 2 `SkipLogic`.

## 4. Datapath from operands to sum and carry-out

```
            a[3:0],b[3:0]                       a[7:4],b[7:4]
                 │                                   │
 1'b0 ──┬──► [ rca0 ]──sum[3:0]           ┌──► [ rca1 ]──sum[7:4]
        │       │ cout0                   │        │ cout1
        │       ▼                         │        ▼
        └──► [ skip0 ] ──────── e ────────┴──► [ skip1 ] ──► cout
             P0 ? 1'b0 : cout0                 P1 ? e : cout1
```

1. Each `RCA4` adds its 4-bit slice, rippling the carry through 4 FAs.
2. In parallel, each `SkipLogic` looks only at the **operands** of its block and works out
   whether every bit in it propagates (`P`).
3. The carry passed to the next block is `cin` (skip) when `P = 1` and the ripple carry
   `cout` when `P = 0`.
4. The sum bits come straight from the `RCA4`s. The skip carry only affects which value
   enters the **next** block's `RCA4`.
5. The final `cout` is the output of the last `SkipLogic` (`skip1`), **not** `rca1.cout`
   directly.

## 5. Meaning of the carry / propagate / skip signals

- **Bit generate** `g_i = a_i & b_i` (`FA.w2`): bit `i` makes a carry by itself.
- **Bit propagate** `p_i = a_i ^ b_i` (`FA.w0`, and again as `SkipLogic.p_i`): bit `i`
  passes on whatever carry comes in.
- **Ripple carry** (`RCA4.c[i]`, `cout0`, `cout1`): carry worked out stage by stage with
  `c_{i+1} = g_i | (p_i & c_i)`.
- **Block propagate** `P = p0 & p1 & p2 & p3`: "this block is four propagates in a row,
  so a carry that enters it will come out unchanged."
- **Skip / select**: `SkipLogic` is a mux with `P` as the select. `P1Cout` is the skip
  path (carry-in sent straight on) and `P0Cout` is the ripple path.
- **Inter-block carry** `e`: the carry into block 1.

The key point: when `P = 1` the block's ripple `cout` is **already equal** to its `cin`,
because every stage just passes the carry along. So the mux picks between two equal
values and the skip **doesn't change the function**. It only shortens the path. `P`
depends only on `a`/`b`, so it is ready before any carry arrives, and a carry that enters
a fully propagating block gets past it through one AND-OR instead of four FA carry
stages.

## 6. Number and arrangement of repeated blocks

- Block size is **4 bits**, fixed by `RCA4` and the 4-bit `SkipLogic` ports.
- `N / 4 = 2` blocks, each made of one `RCA4` and one `SkipLogic` working on the same
  slice `[4k+3 : 4k]`.
- Blocks are chained least significant first: the output of `skip(k)` is the carry into
  both `rca(k+1)` and `skip(k+1)`.
- Instances are written out one by one (`rca0`, `rca1`, `skip0`, `skip1`); only the
  middle of `RCA4` uses an instance array.

## 7. What makes this a carry-skip adder (vs other adders)

- vs **ripple carry**: same FA chain inside each block, but a **bypass mux per block**
  lets a carry jump a fully propagating block.
- vs **carry select**: carry select works out **two** candidate sums per block (for
  cin = 0 and cin = 1) and muxes the **sums**. Carry skip has **one** RCA per block and
  muxes only the **carry**, using the block-propagate signal as the select instead of the
  incoming carry.
- vs **CLA / Kogge–Stone**: there are no group-generate terms and no prefix tree. Only the
  block's **propagate** is computed in parallel; generate still ripples inside each block.

## 8. Quirks in the source I noticed

1. **Duplicated propagate logic.** `SkipLogic` recomputes `p_i = a_i ^ b_i` even though
   each FA already has the same XOR (`w0`). I think the reason is module boundaries: `FA`
   and `RCA4` don't export their propagate bits, so `SkipLogic` has to rebuild them from
   `a`/`b` to stay self-contained and reusable. It costs 4 extra XORs per block, but it
   keeps the ripple path and the skip path independent.
2. **Block 0 has a skip mux it doesn't need.** `skip0.cin` is the constant 0, so
   `P1Cout = P & 0` is always 0 and `e` is always just `cout0` in practice. The skip
   logic on block 0 does nothing (there's no carry-in for it to skip), but the designer
   kept the blocks uniform. For coverage, `skip0.cin` and `skip0.P1Cout` can **never
   toggle**. They are structurally unreachable targets.
3. **Unused `wire e` inside `SkipLogic`.** It's declared but never driven or read. It's
   harmless, but it will show up as a never-toggling net in coverage if it's copied over.
4. **Name reuse:** `e` means something different in `CSkipA8` (the inter-block carry)
   than in `SkipLogic` (unused).
5. **Positional port connections everywhere**, with outputs first (`sum, cout, …`), so
   the argument order matters.

## 9. How the 8-bit organization expands to 16 bits

| item | 8-bit | 16-bit |
|---|---|---|
| block size | 4 | 4 (unchanged; `RCA4` and `SkipLogic` are reused as they are) |
| blocks | 2 | **4**: bits [3:0], [7:4], [11:8], [15:12] |
| `RCA4` instances | 2 | **4** |
| `FA` instances | 8 | **16** (4 per RCA4) |
| `SkipLogic` instances | 2 | **4** |
| inter-block carries | `e` (1 wire) | a vector: carry into block k for k = 0..4, where index 0 is the constant 0 and index 4 is `cout` |
| block ripple carry-outs | `cout0`, `cout1` | one per block, 4 total |
| final `cout` | `skip1` output | output of the **last** SkipLogic (`skip3`) |

Block k (k = 0..3) uses bits `[4k+3 : 4k]` for **both** its `RCA4` and its `SkipLogic`.
Its carry-in is the skip output of block k-1, and 0 for k = 0.

**Worst-case path at 16 bits.** A carry generated at bit 0 ripples through block 0
(it can't be skipped, because the carry is *created* inside it), then skips blocks 1
and 2 through their muxes, then ripples into block 3 to set the upper sum bits. Bits
12–15 depend on that carry rippling through `rca3`, so the last block can't be skipped
for its own sum bits. That's why the first and last blocks are the ones that ripple.
With 4 blocks there are 2 middle blocks that can be skipped, compared with 0 in the
8-bit design. So 16 bits is the first width where the skip actually saves something on
the critical path.

## 10. Likely scaling mistakes

1. **Off-by-4 slicing / wrong block's operands into SkipLogic.** For example, `skip2`
   gets `a[7:4]` instead of `a[11:8]`. Then `P` describes the wrong block. This is only
   wrong when the two blocks' propagate patterns differ *and* that block's carry-in and
   ripple carry-out differ, so it can get through simple tests.
2. **Missing skip mux** — `rca_cout[k]` wired straight into block k+1. Every functional
   test still passes (the function is the same), but the design is now just a 16-bit RCA.
   Only reading the RTL catches it.
3. **Swapped mux inputs** (`P ? cout : cin`). This breaks the adder whenever `P = 0` and
   the block's carry-in differs from its carry-out (e.g. `0x000F + 0x0001` at block 1).
4. **`cout` taken from `rca3.cout` instead of the last SkipLogic.** It gives the same
   value (by the argument in §5), but it removes the last skip stage and breaks the
   pattern.
5. **Dropped term in the block-propagate AND** (`P = p0 & p1 & p2`). The design is wrong
   only under a narrow condition (the dropped bit doesn't propagate, the rest do, and
   cin ≠ cout), so the smoke test doesn't catch it.
6. **Carry-vector index off by one**, e.g. feeding `rca(k)` the carry meant for block k+1,
   or leaving the top carry undriven so `cout` is `z`.
7. **Turning the whole adder into one `+` or one big generate loop of FAs** — loses the
   block/skip hierarchy.

## 11. Signal trace (one representative path)

`a = 0x00FF`, `b = 0x0001` on CSkipA8: `p = 1111_1110`, `g = 0000_0001`.

- `a[0]` and `b[0]` are both 1, so in `rca0.fa0` we get `w2 = 1` and `c[1] = 1`. Bits 1–3
  each have `p = 1`, so the carry ripples on: `c[2] = c[3] = 1`, `cout0 = 1`.
- `skip0`: `p = 1110`, so `P = 0`. Then `P0Cout = cout0 = 1` and `e = 1` (ripple path
  chosen).
- `skip1`: bits 7:4 are `F + 0`, so `p = 1111` and `P = 1`. Then `P1Cout = e = 1` and
  `cout = 1` (skip path chosen). In parallel `rca1` ripples `e` through and gets
  `cout1 = 1`, which agrees.
- Result: `sum = 0x00`, `cout = 1`. Path: `a[0] → rca0.fa0.w2 → rca0.c[1..3] → cout0 →
  skip0.P0Cout → e → skip1.P1Cout → cout`.

`a = 0x0F`, `b = 0xF1` gives exactly the same `p`/`g` vectors, so every carry signal
above is identical. The carry logic only ever sees `p` and `g`, never the operands
themselves.
