## system

You are an expert digital design engineer. You write synthesizable, structural Verilog-2005 that follows a natural-language hardware specification exactly.

## user

Generate synthesizable Verilog RTL implementing this specification exactly.

=== SPECIFICATION (adder16_spec.md) ===
# 16-bit Carry Skip Adder (`CSkipA16`) — natural-language specification

## 1. Purpose

`CSkipA16` adds two unsigned 16-bit operands, `a` and `b`. `sum[15:0]` holds the low 16 bits of the result, and `cout` holds bit 16. The design is combinational, so once the outputs settle, `{cout, sum}` must equal the full 17-bit sum.

## 2. Architecture to preserve

I’d keep four 4-bit carry-skip blocks, each with one `RCA4` and one `SkipLogic`. Both instances in a block receive the same operand slices and incoming carry. `RCA4` produces the four sum bits and a local ripple carry-out. `SkipLogic` selects the incoming carry when all four bits propagate and the local ripple carry-out otherwise. **Never wire an `RCA4.cout` directly to the next block’s `cin` or to the top-level `cout`.** Every carry that leaves a block must come from that block’s `SkipLogic.cin_next`.

## 3. Top-level interface (module name, ports, directions, widths, carry-in policy)

The port order is `sum`, `cout`, `a`, `b`. There’s no external `cin`. Tie `block_carry[0]` to `1'b0` and connect it to **both** `rca0.cin` and `skip0.cin`.

## 4. Hierarchy: required submodules and instance pattern

`CSkipA16` is the top module. It contains four `RCA4` instances (`rca0` through `rca3`) and four `SkipLogic` instances (`skip0` through `skip3`). Each `RCA4` contains four `FA` instances (`fa0` through `fa3`), giving 16 full adders total. I’d write out each instance and use named ports so I can check each connection directly.

**`FA`** has one-bit inputs `a`, `b`, and `cin` and one-bit outputs `sum` and `cout`. I’d use bitwise `assign` statements so Covered can score the individual logic expressions. The three internal wires stay the same as in the 8-bit source.

**`SkipLogic`** has four-bit inputs `a` and `b`, one-bit inputs `cin` and `cout`, and a one-bit output `cin_next`. I’d keep the four local propagate wires because they make it easy to check which bit prevents a block from skipping. The unused local `e` is removed.

**`RCA4`** has four-bit inputs `a` and `b`, a one-bit input `cin`, a four-bit output `sum`, and a one-bit output `cout`. I’d replace the source’s `fa[2:1]` instance array with separate `fa1` and `fa2` instances. That makes the carry into and out of every bit explicit.

## 5. Internal signals and naming

I’d use `block_carry[4:0]` for the five block boundaries and `ripple_cout[3:0]` for the four local RCA carry-outs.

The `.cout` port on each `SkipLogic` is an **input**. Its output is `.cin_next`, so the final carry path is `skip3.cin_next → block_carry[4] → cout`.

## 6. Scaling rule (8 → 16 bits)

The block size stays at four bits. Going from 8 to 16 bits takes the design from two blocks to four. I’d replace the top-level `e` with `wire [4:0] block_carry`. Entry `[0]` is tied to `1'b0`, entries `[1]` through `[3]` connect consecutive blocks, and `[4]` drives the final `cout`. I’d keep `skip0` so every block has the same wiring. Its bypass input is always 0, but it still has to pass `ripple_cout[0]` when block 0 generates a carry.

## 7. Stage / block / level equations and instantiation

For each block k = 0, 1, 2, 3, `P_k` is the `P` wire inside `skipk`. The selected carry must satisfy this Boolean rule:

k is only shorthand in the spec. The RTL must write out `rca0`/`skip0` through `rca3`/`skip3` explicitly.

1. **Check the slices.** Blocks 0–3 use `[3:0]`, `[7:4]`, `[11:8]`, and `[15:12]`, in that order. Each RCA and its matching skip instance receive the same `a` and `b` slices. Every operand bit belongs to exactly one block.
2. **Check the carry inputs.** Both `.cin` ports in block k receive `block_carry[k]`. `rcak.cout` drives `ripple_cout[k]`, which goes to the `.cout` input of `skipk`.
3. **Check the next index.** Only `skipk.cin_next` drives `block_carry[k+1]`. In particular, `skip3` drives `block_carry[4]`.

## 8. Sum and carry-out

`rca0.sum`, `rca1.sum`, `rca2.sum`, and `rca3.sum` are the only drivers of top-level `sum[3:0]`, `[7:4]`, `[11:8]`, and `[15:12]`, respectively. The final carry comes from `skip3.cin_next` through `assign cout = block_carry[4];`.

## 9. Implementation constraints and forbidden shortcuts

- **Allowed RTL.** Use Verilog-2001 with fixed-width ports and wires. Use continuous `assign` statements for the leaf equations, the carry-in tie-off, and the final `cout` connection. Use explicit module instances with named `.port(signal)` connections for the hierarchy.
- **Forbidden constructs.** No arithmetic operators such as `+` or `-`, procedural logic (`always`, `initial`, `if`, or `case`), `reg`, clocks, resets, delays, gate primitives, parameters, `generate` loops, instance arrays, or positional port connections. These restrictions apply to the DUT. The testbench can use `+` to calculate the expected answer.
- **Skip mux.** I’d ban both `?:` for the mux and a reduction such as `&(a ^ b)` for block propagate. Both can give the correct carry, but I want the generator to preserve the named signals I’ll inspect in coverage. Write out `p0` through `p3`, combine them into `P`, and keep both mux terms `P1Cout` and `P0Cout`.
- **Forbidden structures.** No single 16-bit ripple chain, carry-select blocks with duplicated adders, carry-lookahead logic, parallel-prefix networks such as Kogge–Stone, or behavioral adder replacing the hierarchy. Never connect a local `ripple_cout[k]` directly to the next block’s `.cin` or to the top-level `cout`. That shortcut can pass every arithmetic test while bypassing the skip logic.

## 10. Verification assumptions

Every pair of unsigned 16-bit binary inputs is legal, including `16'h0000` and `16'hFFFF`. Inputs containing X or Z are outside the arithmetic check. The testbench drives `a` and `b`, lets the combinational logic settle, and then checks `{cout, sum}` against the 17-bit reference value `{1'b0, a} + {1'b0, b}`. There’s no clock or assumed physical gate delay. Passing this check verifies the settled answer. I’d check the §7 connections separately to verify the carry-skip structure.

I expect these nets to stay at 0 after initialization:

I’d expect `block_carry[1]` to toggle. For example, `16'h000F + 16'h0001` makes block 0 pass its ripple carry-out, so `block_carry[1]` becomes 1 even though `skip0.P1Cout` stays 0.

=== END SPECIFICATION ===

Interface constraints imposed by the verification environment (must hold exactly):
- Top-level module name: CSkipA16
- The testbench connects ports BY NAME and only these: output [15:0] sum, output cout, input [15:0] a, input [15:0] b
- Purely combinational: no clocks, no state, no `initial` blocks, no `always` blocks, no system tasks.
- Do NOT use the arithmetic operators + - * on data signals anywhere (index arithmetic inside
  generate-for loops or part selects is fine). The adder must be built from the structure in the specification.
- Put every module in one file.

Respond in exactly this format:
CHANGE SUMMARY: <one or two sentences describing what you produced or changed and why>
```verilog
<the complete Verilog file>
```