You are acting as a plain LLM completion endpoint for a hardware-design experiment.
Rules: apart from reading this one file, do not read, search or run anything (no other files,
no simulation, no synthesis). Answer from your own knowledge only. Use exactly one Write call.
Write your complete answer to the request below, exactly as you would reply, to the file
/home/rosso/Documents/Verilog-Adders/HW/Project2/CSkipA/area_track/iter_04/attempt_0/response.md
Then reply with the single word DONE.

=== SYSTEM ===
You are an expert digital designer. You optimize structural, synthesizable Verilog adders for a Nangate45 standard-cell flow (Yosys + ABC). You propose exactly one explainable structural change at a time and never change the function.

=== USER ===
You are improving a verified 16-bit CSkipA adder (top module `CSkipA16`) using Yosys/ABC synthesis feedback.

## Active objective
AREA track: minimise mapped area A, subject to the hard constraint D <= 1.10 * D0 = 489.37 ps.

## Fixed interface and behaviour (must not change)
Exact top-level header:
`module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);`
Purely combinational: {cout, sum} = a + b as unsigned 16-bit operands, no carry-in, no clock, no state.

## Fixed measurement flow (identical for every design; you cannot change it)
Yosys 0.66: read_verilog; hierarchy; flatten; proc; opt; techmap; opt;
abc -liberty NangateOpenCellLibrary_typical.lib (Nangate45) -constr (driving cell BUF_X1, load 10 fF) -D 220;
then stat -liberty. ABC re-synthesises the flattened logic as an AND-inverter graph (strash, dc2, &dch, &nf),
so purely cosmetic RTL changes (renaming, regrouping equivalent expressions) usually disappear; only real
changes to the logic structure survive. Area = sum of Liberty cell areas; delay = ABC `stime -p`.

## Metrics
| design | area (um^2) | delay (ps) | cells | A/A0 | D/D0 |
|---|---|---|---|---|---|
| baseline | 128.478 | 444.88 | 77 | 1.000 | 1.000 |
| parent (iter_00) | 126.882 | 449.38 | 77 | 0.988 | 1.010 |
| best valid in this track (iter_00) | 126.882 | 449.38 | 77 | 0.988 | 1.010 |

Parent mapped cell mix: {"AND2_X1": 7, "AOI21_X4": 7, "NAND2_X1": 9, "NOR2_X1": 7, "NOR2_X2": 1, "OAI21_X2": 3, "OAI21_X4": 5, "OR2_X1": 6, "OR2_X2": 1, "XNOR2_X1": 21, "XNOR2_X2": 1, "XOR2_X1": 9}
Parent critical path: 16 cell stages on the critical path (NOR2_X2 -> OAI21_X2 -> AOI21_X4 -> OAI21_X2 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> XNOR2_X2); pi25 (\b [1]).  End-point = po3 (\rca3.fa3.sum).

## History of this track (most recent last)
- iter_00 (parent baseline): hypothesis: Block 0's carry-in is the constant 0, so its skip unit is provably useless (when P0=1 the ripple carry-out is already 0), yet ABC cannot prove that ~P0 & cout0 == cout0 and keeps the 4-input propagate AND tree plus the gating gate; removing skip0 and feeding block 1 directly from block 0's ripple ca
  outcome: accepted; A = 126.882 (0.988 x A0), D = 449.38 ps (1.010 x D0), cells = 77; reason: passed every gate, meets the track constraint, not dominated by any valid design so far
- iter_01 (parent iter_00): hypothesis: Replace each skip unit's true 2:1 multiplexer `(P & cin) | (~P & cout)` with the cheaper OR-form `cout | (P & cin)`. This is exactly equivalent because whenever P = 1 the block's ripple carry-out already equals its carry-in, so the `~P` gating term is redundant. ABC cannot prove that across the 4-bi
  outcome: dominated; A = 126.882 (0.988 x A0), D = 449.38 ps (1.010 x D0), cells = 77; reason: valid and within the constraint, but no better than area iter_00 in either area or delay
- iter_02 (parent iter_00): hypothesis: The parent's critical path is a pure 16-stage AOI/OAI ripple from b[1] to sum[15], so ABC is not using the skip units to shorten the path; each skip unit adds area (a 4-input propagate AND tree plus the select logic) and does nothing for delay. Merging blocks 0 and 1 into one 8-bit ripple block, who
  outcome: dominated; A = 126.882 (0.988 x A0), D = 449.38 ps (1.010 x D0), cells = 77; reason: valid and within the constraint, but no better than area iter_00, area iter_01 in either area or delay
- iter_03 (parent iter_00): hypothesis: iter_01 and iter_02 changed only the skip logic and produced a bit-identical netlist (126.882 um^2, 77 cells), which suggests ABC's SAT sweeping already merges each redundant skip output with its ripple carry-out. That leaves only the per-bit ripple mapping, which currently spends about 31 extra two
  outcome: constraint-violating; A = 129.542 (1.008 x A0), D = 496.92 ps (1.117 x D0), cells = 79; reason: violates the area-track constraint: D/D0 = 1.117 > 1.1

## Valid designs from the other track (for context)
- delay track iter_00: A = 129.276, D = 394.16 ps; The 16-stage critical path (one AOI/OAI pair per bit from b[1] to sum[15]) shows ABC sees a pure ripple: the textbook skip mux `P ? cin : ripple_cout` is logica
- delay track iter_01: A = 132.734, D = 448.04 ps; The 13-stage critical path is the classic uniform carry-skip worst case: it ripples through all of block 0 (b[1] -> c4), crosses the middle skip muxes, then rip

## Rules
Architecture-preserving track (carry-skip). REQUIRED to keep:
- ripple-carry blocks built from instances of a full-adder cell module (module name starting with `FA`);
- per block, a skip unit (module name containing `Skip`) that forms the block-propagate signal from the
  block's operand bits and selects the block's carry-in when the block fully propagates, else the ripple
  carry-out; at least 2 skip units in total.
ALLOWED: change block sizes (uniform or variable, e.g. 3-4-5-4 or 2-4-6-4), change the number of blocks,
drop the skip unit where it is provably useless (e.g. a block whose carry-in is the constant 0), share the
per-bit propagate signals between the ripple chain and the skip logic, rewrite cell equations with bitwise
operators, restructure the skip multiplexer, add parameterised or separately named block modules.

FORBIDDEN in every candidate: the arithmetic operators + - * on data signals (index arithmetic inside
part-selects is fine); `always`, `initial`, `reg`, clocks, registers, latches, pipelining, delays (#),
system tasks; any change to the top-module name, port names, directions or widths; an extra carry-in;
anything that changes the result {cout, sum} = a + b (unsigned 16-bit, no carry-in).

Every candidate is rejected unless it compiles with iverilog -Wall, passes the fixed 1,000+-vector
regression, and is proven formally equivalent to the baseline by Yosys (equiv_simple, ports only).

## Parent RTL (iter_00)
```verilog
module FA(output sum, output cout, input a, input b, input cin);
  wire w0, w1, w2;

  assign w0   = a ^ b;
  assign sum  = w0 ^ cin;
  assign w1   = w0 & cin;
  assign w2   = a & b;
  assign cout = w1 | w2;
endmodule

module SkipLogic(output cin_next, input [3:0] a, input [3:0] b, input cin, input cout);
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
endmodule

module RCA4(output [3:0] sum, output cout, input [3:0] a, input [3:0] b, input cin);
  wire [3:1] c;

  FA fa0(.sum(sum[0]), .cout(c[1]), .a(a[0]), .b(b[0]), .cin(cin));
  FA fa1(.sum(sum[1]), .cout(c[2]), .a(a[1]), .b(b[1]), .cin(c[1]));
  FA fa2(.sum(sum[2]), .cout(c[3]), .a(a[2]), .b(b[2]), .cin(c[2]));
  FA fa3(.sum(sum[3]), .cout(cout), .a(a[3]), .b(b[3]), .cin(c[3]));
endmodule

module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  wire [4:0] block_carry;
  wire [3:0] ripple_cout;

  assign block_carry[0] = 1'b0;
  assign cout = block_carry[4];

  // Block 0: carry-in is constant 0, so a skip unit can never change the result
  // (P0 = 1 implies ripple_cout[0] = 0 = block_carry[0]); it is dropped.
  RCA4 rca0(.sum(sum[3:0]),   .cout(ripple_cout[0]), .a(a[3:0]),   .b(b[3:0]),   .cin(block_carry[0]));
  assign block_carry[1] = ripple_cout[0];

  RCA4 rca1(.sum(sum[7:4]),   .cout(ripple_cout[1]), .a(a[7:4]),   .b(b[7:4]),   .cin(block_carry[1]));
  SkipLogic skip1(.cin_next(block_carry[2]), .a(a[7:4]),   .b(b[7:4]),   .cin(block_carry[1]), .cout(ripple_cout[1]));

  RCA4 rca2(.sum(sum[11:8]),  .cout(ripple_cout[2]), .a(a[11:8]),  .b(b[11:8]),  .cin(block_carry[2]));
  SkipLogic skip2(.cin_next(block_carry[3]), .a(a[11:8]),  .b(b[11:8]),  .cin(block_carry[2]), .cout(ripple_cout[2]));

  RCA4 rca3(.sum(sum[15:12]), .cout(ripple_cout[3]), .a(a[15:12]), .b(b[15:12]), .cin(block_carry[3]));
  SkipLogic skip3(.cin_next(block_carry[4]), .a(a[15:12]), .b(b[15:12]), .cin(block_carry[3]), .cout(ripple_cout[3]));
endmodule
```

## Task
Propose ONE structural change to the parent RTL that you expect to improve the active objective while
meeting the hard constraint. Base it on the metrics, the cell mix, the critical path and the history
(do not repeat a change that already failed or had no effect unless you explain what is different).

Return exactly this format and nothing else:
HYPOTHESIS: <one or two sentences: the single structural change and why the metrics above suggest it
will help the active objective>
CHANGE SUMMARY: <what you changed relative to the parent RTL>
```verilog
<the complete Verilog file: every module, synthesizable Verilog-2005>
```
