# Study guide — Carry Skip & Kogge–Stone (Project 1)

> Teaching notes written with Claude (AI). **Not a deliverable.** Your
> `source_architecture_analysis.md` and `adder16_spec.md` must be in your own
> words — use this to understand, then close it and write.

---

## 0. The one idea underneath every adder: generate and propagate

Adding bit *i* only has one hard part: **the carry coming in from the right**.
Everything about RCA, CLA, skip, select, Kogge–Stone is a different answer to
"how fast can I know `c[i]`?"

For each bit position, before any carry exists, you can compute two flags:

| flag | formula | meaning |
|---|---|---|
| **generate** `g_i` | `a_i & b_i` | this bit *creates* a carry no matter what comes in (1+1) |
| **propagate** `p_i` | `a_i ^ b_i` | this bit *passes along* whatever carry comes in (1+0 or 0+1) |
| *(kill)* | `~a_i & ~b_i` | this bit absorbs any incoming carry (0+0) |

Then the whole adder is just:

```
c_{i+1} = g_i | (p_i & c_i)        <- carry recurrence
s_i     = p_i ^ c_i                <- sum bit
```

**Intuition:** a carry is a ball rolling left. `g` drops a ball, `p` is a
smooth tube that lets it roll through, `kill` is a wall. The slow case is a
long run of tubes: a ball dropped at bit 0 must roll through every `p` to reach
bit 15. That worst case is `0xFFFF + 0x0001` — remember it, it's the most
important test vector in this project.

Every architecture below is a trick for *not waiting* for that ball.

---

## 1. Carry Skip Adder (source: `Carry Skip Adder/CSkipA8.v`)

### 1.1 Idea

Chop the word into blocks (here: 4 bits). Inside a block, carries ripple
normally. But ask one extra question per block:

> **"Does every bit in this block propagate?"**  `P_block = p0 & p1 & p2 & p3`

If yes, the block is four tubes in a row — whatever carry enters will exit
unchanged. So you can **skip** the carry straight past the block instead of
waiting for it to roll through four full adders.

```
                 block 0 (bits 3:0)            block 1 (bits 7:4)
 cin=0 ──┬──► [ RCA4 ]──cout0──┐        ┌──► [ RCA4 ]──cout1──┐
         │                     ▼        │                     ▼
         └──────────────► [ SkipLogic ]─┴─e─────────► [ SkipLogic ]──► cout
                           P ? cin : cout              P ? e : cout1
```

`SkipLogic` is a 2:1 mux built from gates:
`cin_next = (P & cin) | (~P & cout)`.

### 1.2 The subtle point you must be able to explain

When `P_block = 1`, the ripple output `cout` of that block **already equals**
`cin` (four tubes pass the ball unchanged). So the mux picks between two values
that are logically *equal*. **The skip path does not change the function — only
the delay.**

Consequences (great material for your report):

1. A zero-delay functional simulation (Icarus with `#10` per vector) can never
   show the speed benefit. You verify *correctness*; the speed claim lives in
   the structure, which is why the **architecture audit** exists.
2. If the LLM wires `rca_k.cout` straight into block k+1 and forgets the skip
   mux, **every functional test still passes**. That is an architecture
   violation that only reading the RTL catches. (Good "likely scaling
   mistake" — think about why.)
3. A bug in `P` (e.g. dropping one `p` term so P = p0&p1&p2) only matters when
   the dropped bit does *not* propagate but the others do, **and** the block's
   cin differs from its ripple cout. That's a narrow condition — a perfect
   case for "the initial tests missed it, coverage-guided tests found it".

### 1.3 Things to notice in the 8-bit source (go read the file with these)

- Modules: `FA`, `RCA4` (has a `cin` port), `SkipLogic`, top `CSkipA8`
  (no carry-in port). Write down every port and internal wire (`w0..w2`,
  `c[3:1]`, `p0..p3`, `P`, `nP`, `P1Cout`, `P0Cout`, `e`, `cout0`, `cout1`).
- `SkipLogic` **recomputes** `p_i = a_i ^ b_i` itself, even though the FAs
  inside `RCA4` compute the same XOR (`w0`). Duplicated logic — why might the
  designer have done that? (Hint: module boundaries / reuse.)
- Block 0's carry-in is the constant `1'b0`, yet it still gets a `SkipLogic`.
  With `cin = 0`, the `P & cin` term is always 0, so `skip0` is pure overhead.
  This matters twice:
  - **Spec decision:** keep it (faithful to the source) or drop it? Either is
    defensible — *say which and why* in the spec.
  - **Coverage:** `skip0.cin` and `skip0.P1Cout` can never toggle. Those are
    *structurally unreachable* targets you'll justify in Phase V, not chase.
- `cout` of the whole adder comes from the **last SkipLogic**, not from the
  last RCA.

### 1.4 Signal-trace practice (the PDF says to be ready for this)

Trace `a[0]` → `cout` for `a = 0x00FF, b = 0x0001` in the 8-bit design:
which `p`s are 1, what is `P` for each block, which mux input is selected,
what is `e`? Then do it for `a = 0x0F, b = 0xF1`. Write the trace in your own
words in the analysis.

### 1.5 Scaling to 16 bits — questions your analysis must answer

- How many 4-bit blocks? How many `RCA4`, `SkipLogic`, `FA` instances?
- What is the name/index of each inter-block carry (`e` becomes a vector?)
- Which bits feed which block's `SkipLogic`? (Off-by-4 slicing is the #1 bug.)
- Where does the final `cout` come from?
- What's the worst-case path now? (Ripple through block 0, skip 1–2, ripple
  through block 3 — think about why the *first and last* blocks can't be
  skipped.)
- Name ≥3 likely scaling mistakes (see 1.2 #2, slicing, cout source, mux
  inputs swapped, wrong block's `a/b` into SkipLogic, …).

---

## 2. Kogge–Stone Adder (source: `Kogge-Stone Adder/KSA8.v`)

### 2.1 Idea: carries as a *prefix* problem

Define a **group** (G, P) for a span of bits `[i:j]`:
*G[i:j]* = "this span produces a carry out on its own",
*P[i:j]* = "this span passes a carry straight through".

Two adjacent spans combine with one operator (the **BigCircle**):

```
(G_hi, P_hi) ∘ (G_lo, P_lo) = ( G_hi | (P_hi & G_lo),  P_hi & P_lo )
```

Read it as: "the combined span produces a carry if the high part produces one,
OR the high part passes through a carry the low part produced."

The carry into bit i+1 is just `G[i:0]`. So computing all carries =
computing all prefixes `G[0:0], G[1:0], …, G[15:0]`. Kogge–Stone does it in
**log₂N levels**, doubling the span each level:

| level | combine with the node this far to the right | span after level |
|---|---|---|
| 1 | distance 1 | 2 bits |
| 2 | distance 2 | 4 bits |
| 3 | distance 4 | 8 bits |
| 4 (new at 16 bits!) | distance 8 | 16 bits |

Bits whose span already reaches bit 0 just pass through to the next level
(no node). Count the nodes per level yourself: for N = 8 it's 7 + 6 + 4 = 17
`BigCircle`s (check that against the source).

### 2.2 The four cell types in the source

| cell | does | role |
|---|---|---|
| `Square` | `g = a&b`, `p = a^b` | pre-processing (level 0) |
| `BigCircle` | the ∘ operator above | prefix tree nodes |
| `SmallCircle` | buffer `c_i = G_i` | extracts the group generate as the carry |
| `Triangle` | `s_i = p_i ^ c_{i-1}` | post-processing (sum) |

### 2.3 Things to notice in the 8-bit source

- **Wire naming is weird on purpose-ish:** `g1[14:8]`, `g2[20:15]`, `g3[24:21]`
  — each node gets a globally unique number, not a (level, bit) pair. Work out
  the mapping: `g1[8]` is level 1 at bit 1, `g2[15]` is level 2 at bit 2, …
  Build a table of `node number → (level, bit, span)` — it is the single most
  useful thing in your KSA analysis. For 16 bits you'll want to **choose a
  clearer naming scheme in your spec** (e.g. `G_L[level][bit]`) — that's a
  legitimate scaling decision, document it.
- `c[i]` here means carry **out of** bit i (into bit i+1). So
  `sum[i] = p[i] ^ c[i-1]` and `sum[0] = p[0] ^ cin`. This off-by-one is the
  #1 KSA bug — the PDF even lists it.
- `cin` is a constant 0 and there's no carry-in port.
- Some nodes compute a `P` output that nobody ever uses (any node whose span
  reaches bit 0 — its P is never consumed). Dead logic, but it still shows up
  in toggle coverage. Explain it rather than chase it.

### 2.4 Signal-trace practice

Trace how `c[5]` is formed in KSA8: `c[5] = g3[22]` ← `BigCircle(g2[18], g1[8])`.
What span does `g2[18]` cover? `g1[8]`? Then trace `0x00FF + 0x0001`
through the tree and find the level at which bit 7 first "learns" that bit 0
generated a carry.

### 2.5 Scaling to 16 bits — questions your analysis must answer

- How many levels? Nodes per level? Total BigCircles? (Do the counting.)
- For level k and bit i: what is the predecessor index? When is there no node?
- Which level's output is the final carry for each bit? (Not all at level 4!)
- Where does `cout` come from?
- ≥3 likely mistakes: wrong predecessor (`i-d` off by one), missing level 4,
  sum-bit carry index off by one, cout from the wrong node, level-3 outputs fed
  into level 4 at the wrong distance, pass-through bits dropped.

---

## 3. Coverage concepts you need for Phase V

| metric | what it means | how it behaves on a structural adder |
|---|---|---|
| line | was each statement evaluated? | `assign` lines hit almost immediately; **gate primitives aren't lines at all** |
| toggle 0→1 / 1→0 | did every bit of every net rise *and* fall? | the useful one: "did carry stage 9 ever rise and fall?" |
| combinational | did each logic expression see each input combination that matters? | e.g. did `P & cin` ever see P=1,cin=1? |

**Covered vs gate primitives (I tested this):** with `and (g,a,b);` style leaf
cells, Covered reports line and combinational as `0/0/0 = 100%` — a fake
100% the PDF tells you not to report. With `assign g = a & b;` leaf cells you
get real numbers (the FA went to 5 lines, 17 expression cases). Both are
structural gate-level descriptions; neither uses `+`.
**Recommendation:** have your spec require leaf cells written with `assign` and
bitwise operators only. Your call — but if you keep primitives, say in the
report that line/comb are not applicable.

**Toggle depends on order.** A net toggles 1→0 only if one pattern sets it to
1 and a *later* pattern sets it to 0. Patterns are a sequence, not a set.

**Unreachable targets:** a signal tied to a constant (block-0 `cin`, KSA
`cin`) can never toggle. Justify, don't chase.

**Instance vs module level:** Covered's default summary merges all instances
of a module (any FA toggling `w1` counts for "FA"). The flow also records
per-instance numbers, which is what "did *every* carry stage toggle?" needs.

**Coverage ≠ correctness.** Coverage says "this wire wiggled"; only the golden
model says "and the answer was right". Swap the two inputs of a CSkipA skip
mux and its select line still toggles happily — coverage looks fine — while
every vector with `P=0` and block `cin ≠ cout` produces a wrong sum.

---

## 4. How precise must the spec be? (example on a design you did NOT pick)

Vague (bad): *"Make a 16-bit ripple carry adder by chaining full adders."*

Precise (good — this is the level of detail to aim for):

> Top module `RCA16`, ports `output [15:0] sum, output cout, input [15:0] a,
> input [15:0] b`; no carry-in port; internal carry-in is the constant `1'b0`.
> Submodule `FA(output sum, output cout, input a, input b, input cin)` with
> `sum = a ^ b ^ cin`, `cout = (a & b) | ((a ^ b) & cin)`, written as `assign`
> statements using only bitwise operators. Internal wire `c[16:0]`, `c[0] =
> 1'b0`. Exactly 16 FA instances `fa[i]`, i = 0..15, created by a
> `generate for`; instance i connects `a[i], b[i], c[i]` → `sum[i], c[i+1]`.
> `cout = c[16]`. No `+`, `-`, `always`, `reg`, `initial`, or clocks.

Notice: every connection is an index equation, every count is a number, every
forbidden shortcut is named. Do the same for your two (Appendix A template in
the PDF gives the 10 headings).

**Spec decisions you'll need to make (my recommendation in brackets):**

| decision | options | rec. |
|---|---|---|
| top names | anything consistent | `CSkipA16`, `KSA16` (already in `arch.json`) |
| leaf-cell style | gate primitives vs `assign` bitwise | `assign` (coverage) |
| repetition | explicit instances vs `generate for` | generate for blocks/levels |
| CSkipA block size | 4 (source) / other | 4 — preserves source |
| CSkipA block-0 skip logic | keep vs drop | keep (faithful) and justify |
| KSA naming | source's global numbering vs (level, bit) | (level, bit) — clearer |
| KSA cell names | keep `Square/BigCircle/SmallCircle/Triangle` | keep — shows fidelity |
| carry-in | none (both sources tie it to 0) | none at top level |

---

## 5. Understanding check — answer these before writing

1. Why does `0xFFFF + 0x0001` stress every architecture? What does it do to
   each block's `P` in CSkipA16? Which KSA level resolves bit 15's carry?
2. In CSkipA, if `P=1`, why is the mux choice functionally irrelevant? Then
   what *is* the skip logic for?
3. In KSA16, how many BigCircles in level 4, and what does each combine?
4. Give one bug per architecture that **passes** the smoke test. (Hint: think
   about which bugs only fire under narrow operand conditions.)
5. Why can't coverage tell you the design is correct?

If you can answer all five out loud, you're ready to write.
