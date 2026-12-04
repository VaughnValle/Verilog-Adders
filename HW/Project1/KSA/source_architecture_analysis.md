# Source architecture analysis — Kogge–Stone Adder (KSA8)

*Drafted with Claude (claude-opus-5-5), 2026-12-04, per course instructions that this material is AI-generated.*

## 1. Selected architecture and source files

- **Architecture:** Kogge–Stone parallel-prefix adder, 8 bits.
- **Source file:** `Kogge-Stone Adder/KSA8.v` in the Verilog-Adders repository (one
  file, five modules). There are no `parameter`s, and every width and index is
  hard-coded.
- **Style:** structural gate-level Verilog using primitives (`and`, `or`, `xor`, `buf`).
  Every prefix node is written out by hand; there is no `generate` and no `+`.

## 2. Modules, ports, and internal signals

The four cell names follow the usual prefix-adder diagram symbols.

### `Square` — pre-processing (bit generate / propagate)
`module Square(output G, P, input Ai, Bi);`
`G = Ai & Bi` (generate), `P = Ai ^ Bi` (propagate).

### `BigCircle` — the prefix operator ∘
`module BigCircle(output G, P, input Gi, Pi, GiPrev, PiPrev);`
Internal wire `e = Pi & GiPrev`. Outputs `G = e | Gi` and `P = Pi & PiPrev`.

`(Gi, Pi)` is the **upper** (more significant) group and `(GiPrev, PiPrev)` is the
**lower** group just below it. The combined group generates a carry if the upper part
generates one, **or** the upper part propagates and the lower part generates. It
propagates only if both parts propagate.

### `SmallCircle` — carry extraction
`module SmallCircle(output Ci, input Gi);` → `buf(Ci, Gi)`. It's just a buffer that
renames a group-generate covering `[i:0]` as the carry `c[i]`.

### `Triangle` — post-processing (sum bit)
`module Triangle(output Si, input Pi, CiPrev);` → `Si = Pi ^ CiPrev`.

### `KSA8` — top level
`module KSA8(output [7:0] sum, output cout, input [7:0] a, b);`

| signal | width | meaning |
|---|---|---|
| `sum`, `cout` | out 8 / 1 | result; `cout` = `buf(c[7])` |
| `a`, `b` | in 8 | unsigned operands |
| `cin` | wire 1 | `wire cin = 1'b0;`, an internal constant (**no carry-in port**) |
| `g[7:0]`, `p[7:0]` | wire | bit generate / propagate from `sq[7:0]` |
| `g1[14:8]`, `p1[14:8]` | wire | level-1 group G/P (7 nodes) |
| `g2[20:15]`, `p2[20:15]` | wire | level-2 group G/P (6 nodes) |
| `g3[24:21]`, `p3[24:21]` | wire | level-3 group G/P (4 nodes) |
| `c[7:0]` | wire | `c[i]` = carry **out of** bit i = `G[i:0]` |

Instances: `Square sq[7:0]` (an instance array, bit i → `sq[i]`), 17 `BigCircle`s named
`bc<level>_<node#>`, 8 `SmallCircle`s `sc0..sc7`, 8 `Triangle`s `tr0..tr7`, and one `buf`
for `cout`.

## 3. Node numbering → (level, bit, span)

The source gives each prefix node a **single running number**, continuing across
levels, not a (level, bit) pair. This is the decoded mapping (span = bits covered by
that node's G/P):

| node | level | bit | span | upper input | lower input |
|---|---|---|---|---|---|
| `g1[8]` | 1 | 1 | 1:0 | g[1] | g[0] |
| `g1[9]` | 1 | 2 | 2:1 | g[2] | g[1] |
| `g1[10]` | 1 | 3 | 3:2 | g[3] | g[2] |
| `g1[11]` | 1 | 4 | 4:3 | g[4] | g[3] |
| `g1[12]` | 1 | 5 | 5:4 | g[5] | g[4] |
| `g1[13]` | 1 | 6 | 6:5 | g[6] | g[5] |
| `g1[14]` | 1 | 7 | 7:6 | g[7] | g[6] |
| `g2[15]` | 2 | 2 | 2:0 | g1[9] (2:1) | g[0] (0:0) |
| `g2[16]` | 2 | 3 | 3:0 | g1[10] (3:2) | g1[8] (1:0) |
| `g2[17]` | 2 | 4 | 4:1 | g1[11] (4:3) | g1[9] (2:1) |
| `g2[18]` | 2 | 5 | 5:2 | g1[12] (5:4) | g1[10] (3:2) |
| `g2[19]` | 2 | 6 | 6:3 | g1[13] (6:5) | g1[11] (4:3) |
| `g2[20]` | 2 | 7 | 7:4 | g1[14] (7:6) | g1[12] (5:4) |
| `g3[21]` | 3 | 4 | 4:0 | g2[17] (4:1) | g[0] (0:0) |
| `g3[22]` | 3 | 5 | 5:0 | g2[18] (5:2) | g1[8] (1:0) |
| `g3[23]` | 3 | 6 | 6:0 | g2[19] (6:3) | g2[15] (2:0) |
| `g3[24]` | 3 | 7 | 7:0 | g2[20] (7:4) | g2[16] (3:0) |

Decoding rule: level 1 node n is bit `n - 7`, level 2 node n is bit `n - 13`, and level 3
node n is bit `n - 17`. At level k (distance `d = 2^(k-1)`), the node for bit i takes
bit i's group from the previous level as its upper input and bit `i - d`'s **most recent**
group as its lower input. "Most recent" matters: when bit `i - d` got no node at the
previous level, the source reaches back to whatever level last computed it (e.g. `g2[15]`
uses `g[0]`, and `g3[22]` uses `g1[8]`). That's just a pass-through drawn as a direct
wire.

## 4. Hierarchy

```
KSA8
├── sq[7:0]      : Square       (level 0, one per bit)
├── bc1_8..bc1_14  : BigCircle  (level 1, distance 1, 7 nodes, bits 1..7)
├── bc2_15..bc2_20 : BigCircle  (level 2, distance 2, 6 nodes, bits 2..7)
├── bc3_21..bc3_24 : BigCircle  (level 3, distance 4, 4 nodes, bits 4..7)
├── sc0..sc7     : SmallCircle  (c[i] = final group generate of bit i)
├── tr0..tr7     : Triangle     (sum[i] = p[i] ^ c[i-1], sum[0] = p[0] ^ cin)
└── buf          (cout = c[7])
```
Totals: 8 Square, 17 BigCircle, 8 SmallCircle, 8 Triangle.

## 5. Datapath from operands to sum and carry-out

1. **Pre-processing:** each bit makes `g[i] = a[i] & b[i]` and `p[i] = a[i] ^ b[i]`.
2. **Prefix tree, log₂8 = 3 levels.** At level k every bit i ≥ d = 2^(k-1) combines its
   current group with the group d positions lower. After level k each bit's group covers
   `min(2^k, i+1)` bits ending at bit i. After 3 levels every bit's group reaches bit 0.
3. **Carry extraction:** `c[i] = G[i:0]` through a `SmallCircle`. Each bit takes this
   from the level where its span first reaches 0: bit 0 from `g[0]` (level 0), bit 1 from
   level 1, bits 2–3 from level 2, bits 4–7 from level 3.
4. **Post-processing:** `sum[i] = p[i] ^ c[i-1]` for i ≥ 1, and `sum[0] = p[0] ^ cin`
   with `cin = 0`.
5. **Carry-out:** `cout = c[7] = G[7:0]`.

Important: `c[i]` is the carry **out of** bit i (into bit i+1), so the sum of bit i
uses `c[i-1]`. This off-by-one is easy to get wrong.

## 6. Meaning of the generate / propagate / prefix signals

- `g[i]`, `p[i]`: one-bit generate (1+1) and propagate (1+0 / 0+1).
- `G[i:j]` (the `gL[...]` wires): the bit range `i..j` produces a carry out of bit i by
  itself, whatever carry comes in at bit j.
- `P[i:j]` (the `pL[...]` wires): every bit in `i..j` propagates, so a carry entering
  at bit j would come out of bit i.
- **Prefix:** the carry into bit i+1 is `G[i:0]`, so computing all carries means computing
  every prefix of the ∘ operator. Since ∘ is associative, the prefixes can be computed in
  parallel as a tree instead of in sequence.

## 7. Number and arrangement of repeated cells

| level | distance d | nodes (bits d..7) | span after level |
|---|---|---|---|
| 1 | 1 | 7 | 2 |
| 2 | 2 | 6 | 4 |
| 3 | 4 | 4 | 8 |

At level k there are `N - 2^(k-1)` nodes. Bits below d don't get a node (their span
already reaches 0) and are passed through. One Square, SmallCircle and Triangle per bit.

## 8. What makes this a Kogge–Stone adder

- It's a **parallel-prefix** adder: carries come from a log₂N-level tree of ∘ nodes, not
  a chain (RCA), skip muxes (CSkipA), or two-level lookahead blocks (CLA).
- Among prefix adders, Kogge–Stone is the one with **minimum depth and fan-out 2**: every
  bit gets a node at every level where it can, and each node's lower input is exactly
  d = 2^(k-1) positions away. That's why there are so many nodes (N·log₂N − N + 1) and so
  many long wires. Brent–Kung or Sklansky would use fewer nodes, with more depth or more
  fan-out.
- The distances double each level (1, 2, 4, …). That doubling is the signature to check
  for in the generated RTL.

## 9. Quirks in the source I noticed

1. **Global node numbering** (`g1[14:8]`, `g2[20:15]`, `g3[24:21]`): wire vectors that
   start at index 8, 15 and 21. They're unique, but the index doesn't tell you the bit,
   so you need the table above. For 16 bits I'll switch to a (level, bit) naming scheme.
2. **Dead P logic.** Once a node's span reaches bit 0, its `P` can never affect an
   output, because carries only need G. In KSA8, no node reads any of `p3[24:21]`.
   `p1[8]`, `p2[15]` and `p2[16]` are read, but only to compute the P of another node
   whose span reaches bit 0 (e.g. `p1[8]` → `p2[16]` → `p3[24]`), so they're dead too.
   These nets are still in the netlist and will appear in toggle coverage, but a wrong
   value on them wouldn't change `sum` or `cout`.
3. **`cin` is a wire with an initializer** (`wire cin = 1'b0;`), not a port, so `tr0`
   computes `p[0] ^ 0`. It can never toggle.
4. **`cout` goes through a `buf` primitive** from `c[7]`, so `cout` and `c[7]` are the
   same net in practice.
5. `Square` uses an instance array (`sq[7:0]`). Everything else is instantiated one by
   one, with positional ports in the order outputs first.

## 10. How the 8-bit organization expands to 16 bits

| item | 8-bit | 16-bit |
|---|---|---|
| levels | log₂8 = 3 (d = 1, 2, 4) | **log₂16 = 4** (d = 1, 2, 4, **8**) |
| nodes per level | 7, 6, 4 | **15, 14, 12, 8** |
| total BigCircles | 17 | **49** |
| Square / SmallCircle / Triangle | 8 each | **16 each** |
| final carry level per bit | bit 0: L0; bit 1: L1; bits 2–3: L2; bits 4–7: L3 | same, plus **bits 8–15: L4** |
| `cout` | `c[7]` | **`c[15]`** |

General rule for 16 bits, level k = 1..4, d = 2^(k-1): for each bit i with `i ≥ d`,
`(G_k[i], P_k[i]) = (G_{k-1}[i], P_{k-1}[i]) ∘ (G_{k-1}[i-d], P_{k-1}[i-d])`. For
`i < d` there is no node, and the value passes through unchanged. Level 4 is completely
new: its 8 nodes (bits 8..15) each combine span `i : i-7` with span `i-8 : 0`.

Naming change: instead of the global numbering I'll use one vector per level
(`G_L1..G_L4`, `P_L1..P_L4`, each `[15:0]`), indexed by **bit**, with the pass-through
bits filled in by plain wire assignments. Then the predecessor is always `[i-d]` of the
previous level, and the "most recent level" lookup in the source becomes automatic.

## 11. Likely scaling mistakes

1. **Missing level 4.** Copying the 8-bit tree (3 levels) and only widening the vectors
   leaves bits 8–15 with spans that never reach bit 0. Then `c[15]` is `G[15:8]` instead
   of `G[15:0]`. `0xFFFF + 0x0001` catches this immediately.
2. **Wrong predecessor distance / off-by-one**, e.g. `i-d-1` or `i-d+1`, or level 4 using
   distance 4 again. This one is subtle: many of these pass the smoke test, because the
   error only shows up when the skipped or doubled bit is the one that decides the carry.
3. **Sum-bit carry index off by one** (`sum[i] = p[i] ^ c[i]` instead of `c[i-1]`).
4. **`cout` from the wrong node**, e.g. `c[14]`, `G_L3[15]`, or left at `c[7]` from the
   8-bit design.
5. **Dropped pass-through bits.** If bits `i < d` aren't forwarded, the next level reads
   an undriven (`z`) or stale wire for its lower input.
6. **Swapped BigCircle inputs** (upper vs lower group). `Gi | (Pi & GiPrev)` is not
   symmetric, so swapping gives the wrong carry when the two halves differ.
7. **Mixing the source's global numbering with bit indices** when extending
   `g1[...]`/`g2[...]`, which ends up wiring a node to the wrong bit.

## 12. Signal trace (one representative path)

**How `c[5]` is formed in KSA8:** `c[5] = sc5(g3[22])`, and
`g3[22] = BigCircle(upper = g2[18], lower = g1[8])`.
`g2[18]` is level 2 at bit 5 (span 5:2), built from `g1[12]` (5:4) and `g1[10]` (3:2).
`g1[8]` is level 1 at bit 1 (span 1:0), built from `g[1]` and `g[0]`. So
`c[5] = G[5:2] ∘ G[1:0] = G[5:0]`, and it feeds `tr6`: `sum[6] = p[6] ^ c[5]`.

**`0x00FF + 0x0001`:** `g = 0000_0001`, `p = 1111_1110`. Bit 0 generates. Bit 7's group
G is 0 after level 1 (7:6) and after level 2 (7:4), because neither span includes
bit 0. At **level 3**, `g3[24] = g2[20] | (p2[20] & g2[16])`, where `p2[20] = 1` (bits
7:4 all propagate) and `g2[16] = G[3:0] = 1`, so `g3[24] = 1`. Bit 7 first learns about
bit 0's carry at level 3. Result: `c[7] = cout = 1`, every `sum[i] = p[i] ^ c[i-1] = 0`,
`sum = 0x00`.
