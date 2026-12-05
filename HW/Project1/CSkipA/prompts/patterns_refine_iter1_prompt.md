## system

You are a hardware verification engineer generating test stimulus for combinational adders. You never compute expected outputs; a separate golden model does.

## user

You are improving the test set of a 16-bit adder using coverage feedback from the Covered tool.

=== DESIGN SPECIFICATION (the RTL follows it; instance and signal names below come from the RTL) ===
# 16-bit Carry Skip Adder (`CSkipA16`) — natural-language specification

## 1. Purpose

`CSkipA16` adds two unsigned 16-bit operands, `a` and `b`. `sum[15:0]` holds the low 16 bits of the result, and `cout` holds bit 16. The design is combinational, so once the outputs settle, `{cout, sum}` must equal the full 17-bit sum.

## 2. Architecture to preserve

I’d keep four 4-bit carry-skip blocks, each with one `RCA4` and one `SkipLogic`. Both instances in a block receive the same operand slices and incoming carry. `RCA4` produces the four sum bits and a local ripple carry-out. `SkipLogic` selects the incoming carry when all four bits propagate and the local ripple carry-out otherwise. **Never wire an `RCA4.cout` directly to the next block’s `cin` or to the top-level `cout`.** Every carry that leaves a block must come from that block’s `SkipLogic.cin_next`.

## 3. Top-level interface (module name, ports, directions, widths, carry-in policy)

```verilog
module CSkipA16(output [15:0] sum, output cout, input [15:0] a, b);
```

The port order is `sum`, `cout`, `a`, `b`. There’s no external `cin`. Tie `block_carry[0]` to `1'b0` and connect it to **both** `rca0.cin` and `skip0.cin`.

## 4. Hierarchy: required submodules and instance pattern

`CSkipA16` is the top module. It contains four `RCA4` instances (`rca0` through `rca3`) and four `SkipLogic` instances (`skip0` through `skip3`). Each `RCA4` contains four `FA` instances (`fa0` through `fa3`), giving 16 full adders total. I’d write out each instance and use named ports so I can check each connection directly.

**`FA`** has one-bit inputs `a`, `b`, and `cin` and one-bit outputs `sum` and `cout`. I’d use bitwise `assign` statements so Covered can score the individual logic expressions. The three internal wires stay the same as in the 8-bit source.

```verilog
wire w0, w1, w2;

assign w0   = a ^ b;
assign sum  = w0 ^ cin;
assign w1   = w0 & cin;
assign w2   = a & b;
assign cout = w1 | w2;
```

**`SkipLogic`** has four-bit inputs `a` and `b`, one-bit inputs `cin` and `cout`, and a one-bit output `cin_next`. I’d keep the four local propagate wires because they make it easy to check which bit prevents a block from skipping. The unused local `e` is removed.

```verilog
wire p0, p1, p2, p3, P, nP, P1Cout, P0Cout;

assign p0 = a[0] ^ b[0];
assign p1 = a[1] ^ b[1];
assign p2 = a[2] ^ b[2];
assign p3 = a[3] ^ b[3];
assign P  = p0 & p1 & p2 & p3;

assign nP       = ~P;
assign P1Cout   = P & cin;
assign P0Cout   = nP & cout;
assign cin_next = P1Cout | P0Cout;
```

**`RCA4`** has four-bit inputs `a` and `b`, a one-bit input `cin`, a four-bit output `sum`, and a one-bit output `cout`. I’d replace the source’s `fa[2:1]` instance array with separate `fa1` and `fa2` instances. That makes the carry into and out of every bit explicit.

```verilog
wire [3:1] c;

FA fa0(.sum(sum[0]), .cout(c[1]), .a(a[0]), .b(b[0]), .cin(cin));
FA fa1(.sum(sum[1]), .cout(c[2]), .a(a[1]), .b(b[1]), .cin(c[1]));
FA fa2(.sum(sum[2]), .cout(c[3]), .a(a[2]), .b(b[2]), .cin(c[2]));
FA fa3(.sum(sum[3]), .cout(cout), .a(a[3]), .b(b[3]), .cin(c[3]));
```

## 5. Internal signals and naming

I’d use `block_carry[4:0]` for the five block boundaries and `ripple_cout[3:0]` for the four local RCA carry-outs.

```verilog
wire [4:0] block_carry;
wire [3:0] ripple_cout;

assign block_carry[0] = 1'b0;
assign cout = block_carry[4];
```

| Block | Slice of `a`, `b`, and `sum` | Drives both `.cin` ports | Local ripple connection | Selected carry |
|---|---|---|---|---|
| 0 | `[3:0]` | `block_carry[0]` | `rca0.cout` → `ripple_cout[0]` → `skip0.cout` | `skip0.cin_next` → `block_carry[1]` |
| 1 | `[7:4]` | `block_carry[1]` | `rca1.cout` → `ripple_cout[1]` → `skip1.cout` | `skip1.cin_next` → `block_carry[2]` |
| 2 | `[11:8]` | `block_carry[2]` | `rca2.cout` → `ripple_cout[2]` → `skip2.cout` | `skip2.cin_next` → `block_carry[3]` |
| 3 | `[15:12]` | `block_carry[3]` | `rca3.cout` → `ripple_cout[3]` → `skip3.cout` | `skip3.cin_next` → `block_carry[4]` |

The `.cout` port on each `SkipLogic` is an **input**. Its output is `.cin_next`, so the final carry path is `skip3.cin_next → block_carry[4] → cout`.

## 6. Scaling rule (8 → 16 bits)

The block size stays at four bits. Going from 8 to 16 bits takes the design from two blocks to four. I’d replace the top-level `e` with `wire [4:0] block_carry`. Entry `[0]` is tied to `1'b0`, entries `[1]` through `[3]` connect consecutive blocks, and `[4]` drives the final `cout`. I’d keep `skip0` so every block has the same wiring. Its bypass input is always 0, but it still has to pass `ripple_cout[0]` when block 0 generates a carry.

## 7. Stage / block / level equations and instantiation

For each block k = 0, 1, 2, 3, `P_k` is the `P` wire inside `skipk`. The selected carry must satisfy this Boolean rule:

```
block_carry[k+1] = (P_k & block_carry[k]) | ((~P_k) & ripple_cout[k])
```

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

| Net | Why it stays at 0 |
|---|---|
| `block_carry[0]`, `rca0.cin`, `rca0.fa0.cin`, and `skip0.cin` | These are all connected to the same `1'b0` tie-off. |
| `rca0.fa0.w1` | `w1 = w0 & cin`, and this full adder always receives `cin = 0`. |
| `skip0.P1Cout` | `P1Cout = P & cin`, and this skip block always receives `cin = 0`. |

I’d expect `block_carry[1]` to toggle. For example, `16'h000F + 16'h0001` makes block 0 pass its ripple carry-out, so `block_carry[1]` becomes 1 even though `skip0.P1Cout` stays 0.

=== END ===

Current patterns, applied IN THIS ORDER (toggle coverage needs a signal to go 0->1 AND 1->0 between
consecutive patterns, so the order and the values of neighbouring patterns matter):
I01: a=0x0000 b=0x0000  # All zeros: baseline, every block kills (P=0, no generate), cout=0
I02: a=0xFFFF b=0xFFFF  # All ones: every bit generates, every block ripple carry-out is 1, final cout=1
I03: a=0xFFFF b=0x0000  # All bits propagate (P=1 in every block) but block_carry[0]=0, so skip muxes pass 0 via P1Cout and cout stays 0
I04: a=0xFFFF b=0x0001  # Full LSB-to-MSB propagation: block 0 generates, blocks 1-3 have P=1 with cin=1 so skip path (P1Cout) is used in each, cout=1
I05: a=0x0001 b=0xFFFF  # Operand-swapped version of full-chain propagation to check symmetry, cout=1
I06: a=0xAAAA b=0x5555  # Alternating bits with complementary operands: every bit propagates in all blocks, no carry-in so no carry anywhere
I07: a=0xAAAA b=0x5556  # Alternating pattern with generate at bit 1 that then propagates upward through all later blocks to cout
I08: a=0x5555 b=0x5555  # Alternating bits, generate on even bits only, local carries inside each block with no cross-block propagation chain
I09: a=0xAAAA b=0xAAAA  # Alternating bits, generate on odd bits, top bit generates giving cout=1
I10: a=0x000F b=0x0001  # Block 0 ripples a carry to its top and skip0 passes ripple_cout (P0Cout path); block 1 absorbs it (P=0, no carry out)
I11: a=0x00FF b=0x0001  # Carry generated in block 0 then skipped through block 1 (P1=1, cin=1), absorbed in block 2
I12: a=0x0FFF b=0x0001  # Carry crosses blocks 1 and 2 via skip path, absorbed in block 3, cout=0
I13: a=0xFFF0 b=0x0010  # Block 0 has no carry; generate at bit 4 (start of block 1), skipped through blocks 2 and 3 to cout=1
I14: a=0x8000 b=0x8000  # Only MSB generates: carry generated inside block 3, reaches cout via skip3 P0Cout path, no lower carries
I15: a=0x7FFF b=0x0001  # Ripple across all bits up to bit 15 with no final carry; block 3 has P=1? and cin=1 but cout=0 check: full chain ending at MSB sum
I16: a=0x0001 b=0x0002  # No carry propagation, no generate: independent bits, cout=0
I17: a=0x8000 b=0x0001  # One-hot operands at opposite ends, no carries, cout=0
I18: a=0x0100 b=0x0F00  # Generate at bit 8 plus propagate through rest of block 2, local carry exits block 2 into block 3 and is absorbed
I19: a=0x1234 b=0xEDCB  # Random-looking bitwise-complement pair: P=1 in all blocks with block_carry[0]=0, skip passes 0, cout=0
I20: a=0xA5C3 b=0x3E7D  # Random mix of generate/propagate/kill across blocks
I21: a=0xDEAD b=0xBEEF  # Random operands producing mixed block carries and cout=1
I22: a=0x0F0F b=0x00F1  # Block 0 generate then carry skipped through block 1 (P=1), absorbed in block 2
I23: a=0x3C5A b=0x96E1  # Random operands, mixed carries across block boundaries

Current coverage (instance level): {"line": {"hit": 118, "total": 118, "percent": 100.0}, "toggle_0to1": {"hit": 324, "total": 330, "percent": 98.18}, "toggle_1to0": {"hit": 324, "total": 330, "percent": 98.18}, "comb": {"hit": 396, "total": 402, "percent": 98.51}}

Functional coverage (cskipa_nearskip, computed from the operands): {"mux_cross": {"hit": 21, "total": 21, "percent": 100.0}, "near_skip": {"hit": 5, "total": 16, "percent": 31.25}}
Lines starting with FUNC are functional-coverage bins that no pattern has hit yet. Each one names the exact operand condition required; hitting them matters more than the structural targets, because each FUNC near-skip bin is the condition under which a specific wiring bug would change the output.

Uncovered targets (instance paths are relative to the testbench; `dut` is the CSkipA16 instance):
FUNC   near-skip block 0 (bits 3:0): bit 1 must be the ONLY non-propagating bit (a[1] == b[1]) while bits [0, 2, 3] propagate (a != b there), AND block 0's carry-in block_carry[0] must differ from its ripple carry-out ripple_cout[0]
FUNC   near-skip block 0 (bits 3:0): bit 2 must be the ONLY non-propagating bit (a[2] == b[2]) while bits [0, 1, 3] propagate (a != b there), AND block 0's carry-in block_carry[0] must differ from its ripple carry-out ripple_cout[0]
FUNC   near-skip block 0 (bits 3:0): bit 3 must be the ONLY non-propagating bit (a[3] == b[3]) while bits [0, 1, 2] propagate (a != b there), AND block 0's carry-in block_carry[0] must differ from its ripple carry-out ripple_cout[0]
FUNC   near-skip block 1 (bits 7:4): bit 5 must be the ONLY non-propagating bit (a[5] == b[5]) while bits [4, 6, 7] propagate (a != b there), AND block 1's carry-in block_carry[1] must differ from its ripple carry-out ripple_cout[1]
FUNC   near-skip block 1 (bits 7:4): bit 7 must be the ONLY non-propagating bit (a[7] == b[7]) while bits [4, 5, 6] propagate (a != b there), AND block 1's carry-in block_carry[1] must differ from its ripple carry-out ripple_cout[1]
FUNC   near-skip block 2 (bits 11:8): bit 9 must be the ONLY non-propagating bit (a[9] == b[9]) while bits [8, 10, 11] propagate (a != b there), AND block 2's carry-in block_carry[2] must differ from its ripple carry-out ripple_cout[2]
FUNC   near-skip block 2 (bits 11:8): bit 10 must be the ONLY non-propagating bit (a[10] == b[10]) while bits [8, 9, 11] propagate (a != b there), AND block 2's carry-in block_carry[2] must differ from its ripple carry-out ripple_cout[2]
FUNC   near-skip block 2 (bits 11:8): bit 11 must be the ONLY non-propagating bit (a[11] == b[11]) while bits [8, 9, 10] propagate (a != b there), AND block 2's carry-in block_carry[2] must differ from its ripple carry-out ripple_cout[2]
FUNC   near-skip block 3 (bits 15:12): bit 12 must be the ONLY non-propagating bit (a[12] == b[12]) while bits [13, 14, 15] propagate (a != b there), AND block 3's carry-in block_carry[3] must differ from its ripple carry-out ripple_cout[3]
FUNC   near-skip block 3 (bits 15:12): bit 13 must be the ONLY non-propagating bit (a[13] == b[13]) while bits [12, 14, 15] propagate (a != b there), AND block 3's carry-in block_carry[3] must differ from its ripple carry-out ripple_cout[3]
FUNC   near-skip block 3 (bits 15:12): bit 14 must be the ONLY non-propagating bit (a[14] == b[14]) while bits [12, 13, 15] propagate (a != b there), AND block 3's carry-in block_carry[3] must differ from its ripple carry-out ripple_cout[3]
TOGGLE adder16_tb_stimulus.dut.block_carry: never 0->1 bits [0], never 1->0 bits [0]
TOGGLE adder16_tb_stimulus.dut.rca0.cin: never 0->1 bits [0], never 1->0 bits [0]
TOGGLE adder16_tb_stimulus.dut.rca0.fa0.cin: never 0->1 bits [0], never 1->0 bits [0]
TOGGLE adder16_tb_stimulus.dut.rca0.fa0.w1: never 0->1 bits [0], never 1->0 bits [0]
TOGGLE adder16_tb_stimulus.dut.skip0.cin: never 0->1 bits [0], never 1->0 bits [0]
TOGGLE adder16_tb_stimulus.dut.skip0.P1Cout: never 0->1 bits [0], never 1->0 bits [0]
COMB   adder16_tb_stimulus.dut.rca0.fa0 line 5: `assign sum = w0 ^ cin` sub1 (2/4) missed input combos ['01', '11'] of ['00', '01', '10', '11']
COMB   adder16_tb_stimulus.dut.rca0.fa0 line 6: `assign w1 = w0 & cin` sub1 (2/3) missed input combos ['11'] of ['0-', '-0', '11']
COMB   adder16_tb_stimulus.dut.rca0.fa0 line 8: `assign cout = w1 | w2` sub1 (2/3) missed input combos ['1-'] of ['1-', '-1', '00']
COMB   adder16_tb_stimulus.dut.skip0 line 21: `assign P1Cout = P & cin` sub1 (2/3) missed input combos ['11'] of ['0-', '-0', '11']
COMB   adder16_tb_stimulus.dut.skip0 line 23: `assign cin_next = P1Cout | P0Cout` sub1 (2/3) missed input combos ['1-'] of ['1-', '-1', '00']


Task:
1. Propose at most 12 ADDITIONAL patterns, appended after the existing ones. Do not repeat or remove existing patterns.
2. Map every new pattern to the specific uncovered target(s) it is designed to hit, and explain why its operand bits do that.
3. If a target is structurally unreachable (for example a signal tied to a constant), do not make a pattern for it; list it under "unreachable" with the reason.
Do NOT compute expected sums.

Return only JSON:
{"new_patterns": [{"a": "0x....", "b": "0x....", "targets": ["<target>"], "reason": "<why these operands hit it>"}],
  "unreachable": [{"target": "<target>", "why": "<reason>"}]}