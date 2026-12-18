You are acting as a plain LLM completion endpoint for a hardware-design experiment.
Rules: apart from reading this one file, do not read, search or run anything (no other files,
no simulation, no synthesis). Answer from your own knowledge only. Use exactly one Write call.
Write your complete answer to the request below, exactly as you would reply, to the file
/home/rosso/Documents/Verilog-Adders/HW/Project2/CSkipA/delay_track/iter_04/attempt_0/response.md
Then reply with the single word DONE.

=== SYSTEM ===
You are an expert digital designer. You optimize structural, synthesizable Verilog adders for a Nangate45 standard-cell flow (Yosys + ABC). You propose exactly one explainable structural change at a time and never change the function.

=== USER ===
You are improving a verified 16-bit CSkipA adder (top module `CSkipA16`) using Yosys/ABC synthesis feedback.

## Active objective
DELAY track: minimise mapped delay D, subject to the hard constraint A <= 1.25 * A0 = 160.598 um^2.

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
| parent (iter_03) | 141.246 | 377.84 | 84 | 1.099 | 0.849 |
| best valid in this track (iter_03) | 141.246 | 377.84 | 84 | 1.099 | 0.849 |

Parent mapped cell mix: {"AND2_X1": 5, "AND2_X4": 1, "AND3_X1": 1, "AOI211_X1": 1, "AOI21_X1": 1, "AOI21_X4": 7, "AOI221_X1": 2, "INV_X1": 1, "NAND2_X1": 11, "NAND3_X1": 2, "NOR2_X1": 7, "NOR2_X2": 3, "OAI21_X2": 2, "OAI21_X4": 5, "OAI22_X2": 1, "OR2_X1": 3, "OR2_X2": 1, "OR3_X1": 1, "OR4_X4": 1, "XNOR2_X1": 14, "XNOR2_X2": 3, "XOR2_X1": 10, "XOR2_X2": 1}
Parent critical path: 13 cell stages on the critical path (NOR2_X2 -> OAI21_X2 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AND2_X4 -> OAI21_X4 -> AOI21_X4 -> AOI21_X4 -> XNOR2_X2); pi23 (\b [1]).  End-point = po4 (\rca2.fa3.sum).

## History of this track (most recent last)
- iter_00 (parent baseline): hypothesis: The 16-stage critical path (one AOI/OAI pair per bit from b[1] to sum[15]) shows ABC sees a pure ripple: the textbook skip mux `P ? cin : ripple_cout` is logically redundant because ripple_cout already equals cin when P=1, so the skip is only a false path, which synthesis drops and static timing ign
  outcome: accepted; A = 129.276 (1.006 x A0), D = 394.16 ps (0.886 x D0), cells = 89; reason: passed every gate, meets the track constraint, not dominated by any valid design so far
- iter_01 (parent iter_00): hypothesis: The 13-stage critical path is the classic uniform carry-skip worst case: it ripples through all of block 0 (b[1] -> c4), crosses the middle skip muxes, then ripples through most of block 3 to sum[15]. Since the parent already makes each block's generate independent of its carry-in, splitting the add
  outcome: dominated; A = 132.734 (1.033 x A0), D = 448.04 ps (1.007 x D0), cells = 85; reason: valid and within the constraint, but no better than baseline, delay iter_00 in either area or delay
- iter_02 (parent iter_00): hypothesis: The parent's critical path is the uniform 4-4-4-4 carry-skip worst case: a full ripple through block 0, the skip muxes, then a full ripple through block 3 to sum[15]. Repartitioning into five variable-size blocks 2-3-4-4-3 (small blocks at both ends, larger in the middle) while keeping every non-fir
  outcome: dominated; A = 132.734 (1.033 x A0), D = 448.04 ps (1.007 x D0), cells = 85; reason: valid and within the constraint, but no better than baseline, delay iter_00, delay iter_01 in either area or delay
- iter_03 (parent iter_00): hypothesis: The parent's critical path starts at b[1] inside block 0 and passes through block 0's carry-out into the skip chain. That carry-out goes through skip0, whose mux with cin = 0 reduces to `~P0 & cout0`. The area track found that ABC cannot prove this equals `cout0`, so the parent keeps an extra AND le
  outcome: accepted; A = 141.246 (1.099 x A0), D = 377.84 ps (0.849 x D0), cells = 84; reason: passed every gate, meets the track constraint, not dominated by any valid design so far

## Valid designs from the other track (for context)
- area track iter_00: A = 126.882, D = 449.38 ps; Block 0's carry-in is the constant 0, so its skip unit is provably useless (when P0=1 the ripple carry-out is already 0), yet ABC cannot prove that ~P0 & cout0 
- area track iter_01: A = 126.882, D = 449.38 ps; Replace each skip unit's true 2:1 multiplexer `(P & cin) | (~P & cout)` with the cheaper OR-form `cout | (P & cin)`. This is exactly equivalent because whenever
- area track iter_02: A = 126.882, D = 449.38 ps; The parent's critical path is a pure 16-stage AOI/OAI ripple from b[1] to sum[15], so ABC is not using the skip units to shorten the path; each skip unit adds a
- area track iter_03: A = 129.542, D = 496.92 ps; iter_01 and iter_02 changed only the skip logic and produced a bit-identical netlist (126.882 um^2, 77 cells), which suggests ABC's SAT sweeping already merges 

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

## Parent RTL (iter_03)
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

// Carry-only ripple chain with carry-in fixed to 0: its carry-out is the
// block generate G, which does not depend on the block carry-in.
// The sum outputs are left unused and are removed by synthesis.
module RCA4Gen(output gen, input [3:0] a, input [3:0] b);
  wire [3:1] c;
  wire [3:0] unused_sum;

  FA fa0(.sum(unused_sum[0]), .cout(c[1]), .a(a[0]), .b(b[0]), .cin(1'b0));
  FA fa1(.sum(unused_sum[1]), .cout(c[2]), .a(a[1]), .b(b[1]), .cin(c[1]));
  FA fa2(.sum(unused_sum[2]), .cout(c[3]), .a(a[2]), .b(b[2]), .cin(c[2]));
  FA fa3(.sum(unused_sum[3]), .cout(gen),  .a(a[3]), .b(b[3]), .cin(c[3]));
endmodule

module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  wire [4:0] block_carry;
  wire [3:0] ripple_cout;
  wire [3:1] block_gen;

  assign block_carry[0] = 1'b0;
  assign cout = block_carry[4];

  // Block 0: carry-in is the constant 0, so its skip unit is provably useless
  // (P0 = 1 implies ripple carry-out = 0 = cin). It is dropped and the ripple
  // carry-out drives the next block directly, removing one gate level from
  // the critical path.
  RCA4 rca0(.sum(sum[3:0]),   .cout(ripple_cout[0]), .a(a[3:0]),   .b(b[3:0]),   .cin(block_carry[0]));
  assign block_carry[1] = ripple_cout[0];

  // Blocks 1-3: the skip mux selects the carry-in when P=1, else the cin-independent generate.
  RCA4 rca1(.sum(sum[7:4]),   .cout(ripple_cout[1]), .a(a[7:4]),   .b(b[7:4]),   .cin(block_carry[1]));
  RCA4Gen gen1(.gen(block_gen[1]), .a(a[7:4]), .b(b[7:4]));
  SkipLogic skip1(.cin_next(block_carry[2]), .a(a[7:4]),   .b(b[7:4]),   .cin(block_carry[1]), .cout(block_gen[1]));

  RCA4 rca2(.sum(sum[11:8]),  .cout(ripple_cout[2]), .a(a[11:8]),  .b(b[11:8]),  .cin(block_carry[2]));
  RCA4Gen gen2(.gen(block_gen[2]), .a(a[11:8]), .b(b[11:8]));
  SkipLogic skip2(.cin_next(block_carry[3]), .a(a[11:8]),  .b(b[11:8]),  .cin(block_carry[2]), .cout(block_gen[2]));

  RCA4 rca3(.sum(sum[15:12]), .cout(ripple_cout[3]), .a(a[15:12]), .b(b[15:12]), .cin(block_carry[3]));
  RCA4Gen gen3(.gen(block_gen[3]), .a(a[15:12]), .b(b[15:12]));
  SkipLogic skip3(.cin_next(block_carry[4]), .a(a[15:12]), .b(b[15:12]), .cin(block_carry[3]), .cout(block_gen[3]));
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
