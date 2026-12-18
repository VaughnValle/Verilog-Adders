# Source architecture analysis — Carry Skip Adder (CSkipA8)

## 1. Selected architecture and source files

The file I looked at is `Carry Skip Adder/CSkipA8.v`. It’s written in structural Verilog. It uses `xor`, `and`, `or`, and `not` gates for the logic, then connects the modules by port position. There are no `assign` statements, parameters, or `generate` blocks. The widths are hardcoded with ranges like `[7:0]` for the top-level adder’s eight-bit operands and `[3:0]` for each four-bit block.

## 2. Modules, ports, parameters, and internal signals

| Module | What it does | Inputs | Outputs |
|---|---|---|---|
| `FA` | Adds `a`, `b`, and `cin` to get a sum bit and a carry-out. | `a`, `b`, `cin` (1 bit each) | `sum`, `cout` (1 bit each) |
| `RCA4` | Chains four full adders together so the carry from each bit feeds the next bit. | `a`, `b` (4 bits each), `cin` (1 bit) | `sum` (4 bits), `cout` (1 bit) |
| `SkipLogic` | Passes `cin` straight through if all four bits propagate the carry. Otherwise, it uses the ripple carry-out, `cout`. | `a`, `b` (4 bits each), `cin`, `cout` (1 bit each) | `cin_next` (1 bit) |
| `CSkipA8` | Adds two eight-bit numbers using a lower and an upper four-bit block, with the starting carry set to `0`. | `a`, `b` (8 bits each) | `sum` (8 bits), `cout` (1 bit) |

**Internal wires**

- In `FA`, `w0 = a ^ b` tells us whether this bit propagates a carry. `w1 = w0 & cin` is the carry passed in from the previous bit when `w0` is high. `w2 = a & b` is the carry generated when both inputs are `1`. ORing `w1` and `w2` gives `cout`.
- In `RCA4`, `c[3:1]` holds the carries between the four adders. `c[1]` goes from bit 0 to bit 1, `c[2]` goes from bit 1 to bit 2, and `c[3]` goes from bit 2 to bit 3.
- In `SkipLogic`, `p0` through `p3` each hold `a[i] ^ b[i]` for their bit. `P` is high when all four propagate, and `nP` is its inverse. `P1Cout = P & cin` passes the incoming carry when `P` is high. `P0Cout = nP & cout` passes the ripple carry when `P` is low. Those two wires are ORed to get `cin_next`. There’s also a wire called `e` that’s unused.
- In `CSkipA8`, `cout0` is the lower block’s ripple carry-out, and `cout1` is the upper block’s ripple carry-out. The top-level `e` carries the output of `skip0` into both `rca1` and `skip1`.

**Carry-in policy.** `CSkipA8` has no carry-in port, so it hardcodes `1'b0` in two places. It connects `1'b0` to `rca0`’s `cin` on line 50 and to `skip0`’s `cin` on line 53.

**Shared inputs.** `rca0` and `skip0` both receive `a[3:0]`, `b[3:0]`, and the same carry-in of 0. `skip0` also receives `cout0`, the ripple carry-out from `rca0`, so it can select which carry goes to the upper block.

### Something odd

The unused wire is **`e` inside `SkipLogic`**. It’s declared on line 28 and never shows up again in that module. There’s another `e` inside `CSkipA8`, and that one actually connects the lower block to the upper block.

## 3. Module hierarchy

- `CSkipA8`
  - **2 × `RCA4`** — `rca0` handles bits `[3:0]`, and `rca1` handles bits `[7:4]`.
    - Each `RCA4` has **4 × `FA`**. They’re `fa0`, `fa[1]`, `fa[2]`, and `fa3`, so there are **8 full adders total**. The declaration `FA fa[2:1](...)` creates the two middle instances.
      - Each `FA` uses 2 `xor`, 2 `and`, and 1 `or` gate.
  - **2 × `SkipLogic`** — `skip0` selects the carry going into the upper block, and `skip1` selects the final `cout`.
    - Each `SkipLogic` uses 4 `xor`, 3 `and`, 1 `not`, and 1 `or` gate.

## 4. Datapath: operands to sum and carry-out

The lower four bits of `a` and `b` go to both `rca0` and `skip0`. The upper four bits go to both `rca1` and `skip1`. As soon as `a` and `b` are available, both halves can calculate which bits generate or propagate a carry, and both skip blocks can calculate their own `P`. Each sum bit still needs its carry-in to settle.

`rca0` starts with `cin = 0` and ripples the carry through the lower four bits to get `sum[3:0]` and `cout0`. If the lower block has `P = 1`, `skip0` can pass that starting `0` straight through to `e`. If `P = 0`, it passes `cout0` to `e`. That same `e` feeds both upper instances. `rca1` uses it to finish `sum[7:4]`, and `skip1` uses it as its carry-in.

`skip1` drives the final `cout`. When the upper block has `P = 1`, `skip1` passes `e` straight to `cout`. When `P = 0`, it passes `cout1` from `rca1`. Taking `cout` directly from `rca1` would give the same settled value, but it would lose the shortcut around the upper carry chain.

## 5. Meaning of the carry / generate / propagate / skip signals

* Generate means a bit produces its own carry. If `a[i]` and `b[i]` are both `1`, its carry-out is `1` regardless of its carry-in.
* Propagate means a bit passes its carry-in through. If exactly one of `a[i]` and `b[i]` is `1`, then `a[i] ^ b[i] = 1` and the carry-out equals the carry-in.
* Block propagate `P` is the AND of the four propagate bits. When `P = 1`, all four bits pass the carry through, so the block’s ripple `cout` equals its `cin`. The skip path gives the same answer and can deliver it sooner because the incoming carry can bypass all four full adders.

## 6. Number and arrangement of repeated blocks

There are two 4-bit blocks, and each one pairs an `RCA4` with a `SkipLogic`. The lower pair (`rca0`, `skip0`) handles bits `[3:0]` and starts with `1'b0`. The upper pair (`rca1`, `skip1`) handles bits `[7:4]` and starts with `e`, the carry selected by `skip0`.

Both pairs are written out explicitly in `CSkipA8`. There’s no loop or `generate` block. Inside each `RCA4`, `fa[2:1]` is a fixed instance array for the two middle full adders.

## 7. What distinguishes this architecture from other adders

* Ripple carry. CSkipA takes a regular 4-bit RCA and adds a mux at the end of each block. If all four bits propagate, the mux passes `cin` straight to the next block. Otherwise, it passes the carry from the RCA.
* Carry select. Both use a mux, but they select different things. Carry select does the addition twice, once assuming `cin = 0` and once assuming `cin = 1`. The actual `cin` selects which sum and carry-out to use. CSkipA does the addition once. Its mux only selects the outgoing carry, and `P` tells it which one to use.
* Carry lookahead / Kogge–Stone. What CSkipA knows ahead of time is whether the incoming carry can pass through all four bits. That’s what `P` tells us. It still relies on the full adders to work out the carry into each bit. A lookahead or prefix adder uses generate and propagate signals to work those carries out ahead of time.

## 8. How the 8-bit organization expands to 16 bits

I’d use four 4-bit blocks, covering `[3:0]`, `[7:4]`, `[11:8]`, and `[15:12]`. That gives me 4 `RCA4`, 4 `SkipLogic`, and 16 `FA` instances.

I’d replace `e` with `wire [4:0] block_carry`. `block_carry[0]` is tied to `1'b0`. Entries `[1]`, `[2]`, and `[3]` each connect one block’s skip output to both inputs that need the carry in the next block. `block_carry[4]` comes from `skip3` and drives the final `cout`.

I’d keep `skip0` so I can wire all four blocks the same way. Its bypass input is always `0`, but its output can still be `1` when it selects the carry from `rca0`.

For a carry generated at bit 0 to reach `sum[15]`, the path is ripple, skip, skip, ripple. Bit 0 generates a carry when both inputs are `1`, which makes its propagate bit `0`. So block 0 has to pass its ripple carry-out. The carry can then skip bits `[7:4]` and `[11:8]` if each block has `P = 1`. Once it reaches bit 12, it still has to ripple through bits 12–14 because `sum[15]` needs the carry into bit 15. `skip3` only drives `cout`.

With 8 bits, the carry goes from the first block straight into the last one, so there’s no whole block it can skip on the way to `sum[7]`. With 16 bits, there are two.

## 9. Likely scaling mistakes (at least three)

I’m using `0xFFFF + 0x0001` as one example smoke-test vector. Whether the full smoke test catches either wiring mistake depends on which other operands it checks.

| Mistake | Would the smoke test catch it? | How I’d catch it |
|---|---|---|
| I connect `rca3.cin` to `block_carry[2]` instead of `block_carry[3]`. The upper four bits now use the carry going into block 2. | **This vector misses it.** Both carries are `1`. A test catches it when the carry into block 2 differs from the carry out, as it does for `0x0F00 + 0x0100`. | I’d try `0x0F00 + 0x0100`. Block 2 takes in 0 and produces 1, so the sum should be `0x1000`. With the wrong index, I get `0x0000`. |
| I give `skip2` the slices `a[7:4]` and `b[7:4]`. It should get `a[11:8]` and `b[11:8]`. | **This vector misses it.** Both blocks have `P = 1`. To expose the mistake, block 1 has to propagate while block 2 changes its incoming carry. `0x00FF + 0x0001` does exactly that. | I’d try `0x00FF + 0x0001`. Block 1 passes a carry into block 2, and block 2 should clear it. Using block 1’s `P` makes `skip2` pass that carry again. I get `0x1100` instead of `0x0100`. |
| I copy block 0 and forget to change `rca1.cin` from `1'b0` to `block_carry[1]`. | Yes. Block 1 needs the carry from bit 3. Tying its input to 0 makes `sum[7:4]` come out as `0xF` when it should be `0x0`. | `0x000F + 0x0001` isolates it. I should see bit 4 turn on and get `0x0010`. |
| I wire the final `cout` straight to `rca3.cout`, bypassing `skip3`. | No. Every input still gives the correct answer. When `P = 0`, `skip3` selects the ripple carry anyway. When `P = 1`, the ripple carry already equals `cin`. | I’d check which wire actually drives `cout`. It should come from `skip3`. Checking the sum and carry values alone can’t tell me whether the bypass is connected. |

## 10. Signal trace (input bit to output)

Writing the bits from `[7:0]`, I get `p = a ^ b = 1111_1110` and `g = a & b = 0000_0001`. Bit 0 is the only position where both inputs are 1, so it generates the carry. Bits 1 through 7 each have exactly one 1, so they all propagate it.

| Block | What happens |
|---|---|
| Lower `[3:0]` | `P = 0` because `p[0] = 0`. The carry from bit 0 ripples through bits 1–3, giving `cout0 = 1`. `skip0` takes the ripple path, so `e = 1`. |
| Upper `[7:4]` | `P = 1` because all four bits propagate. `rca1` produces `cout1 = 1`. `skip1` takes the skip path and passes `e` straight to the final `cout`, so `cout = 1`. |

The full result is `0x100`, so `sum = 0x00` and `cout = 1`. If I follow the carry from `a[0]` to `cout`, this is the path I get (`fa0.w2` is `a[0] & b[0]`):

```
a[0] → rca0.fa0.w2 → rca0.c[1] → rca0.c[2] → rca0.c[3] → cout0 → skip0.P0Cout → e → skip1.P1Cout → cout
```

**Bonus.** I’d use `a = 0x55` and `b = 0xAB`. Both still have a 1 at bit 0, and every other position has exactly one 1 between them. That gives me the same `p = 0xFE` and `g = 0x01`. At a bit that propagates, the carry logic doesn’t care whether the 1 came from `a` or `b`.
