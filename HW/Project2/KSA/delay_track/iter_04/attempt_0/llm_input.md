You are acting as a plain LLM completion endpoint for a hardware-design experiment.
Rules: apart from reading this one file, do not read, search or run anything (no other files,
no simulation, no synthesis). Answer from your own knowledge only. Use exactly one Write call.
Write your complete answer to the request below, exactly as you would reply, to the file
/home/rosso/Documents/Verilog-Adders/HW/Project2/KSA/delay_track/iter_04/attempt_0/response.md
Then reply with the single word DONE.

=== SYSTEM ===
You are an expert digital designer. You optimize structural, synthesizable Verilog adders for a Nangate45 standard-cell flow (Yosys + ABC). You propose exactly one explainable structural change at a time and never change the function.

=== USER ===
You are improving a verified 16-bit KSA adder (top module `KSA16`) using Yosys/ABC synthesis feedback.

## Active objective
DELAY track: minimise mapped delay D, subject to the hard constraint A <= 1.25 * A0 = 149.625 um^2.

## Fixed interface and behaviour (must not change)
Exact top-level header:
`module KSA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);`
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
| baseline | 119.700 | 526.73 | 95 | 1.000 | 1.000 |
| parent (iter_00) | 126.084 | 438.36 | 94 | 1.053 | 0.832 |
| best valid in this track (iter_00) | 126.084 | 438.36 | 94 | 1.053 | 0.832 |

Parent mapped cell mix: {"AND2_X1": 4, "AND3_X2": 1, "AOI21_X1": 4, "AOI21_X2": 1, "AOI21_X4": 1, "AOI221_X1": 1, "AOI222_X2": 1, "AOI22_X1": 2, "CLKBUF_X2": 4, "INV_X1": 1, "NAND2_X1": 16, "NOR2_X1": 9, "OAI211_X1": 3, "OAI211_X2": 2, "OAI21_X1": 4, "OAI21_X2": 2, "OAI21_X4": 1, "OAI221_X2": 1, "OAI22_X1": 2, "OR2_X1": 6, "XNOR2_X1": 20, "XNOR2_X2": 1, "XOR2_X1": 7}
Parent critical path: 11 cell stages on the critical path (OAI211_X2 -> AND3_X2 -> OAI21_X2 -> AOI21_X2 -> OAI21_X2 -> AOI222_X2 -> OAI211_X2 -> OAI221_X2 -> AOI21_X4 -> OAI21_X4 -> XNOR2_X2); pi29 (\b [1]).  End-point = po2 (\tr15.Si).

## History of this track (most recent last)
- iter_00 (parent baseline): hypothesis: The critical path starts with an XOR2_X1 (b[2] -> XOR2_X1 -> AOI221_X2 -> ...), because the prefix network uses the XOR propagate p = a ^ b. Since the carry-in is 0 and only the group generates are needed, I feed the prefix network with the OR "transmit" signal t = a | b instead. This is valid becau
  outcome: accepted; A = 126.084 (1.053 x A0), D = 438.36 ps (0.832 x D0), cells = 94; reason: passed every gate, meets the track constraint, not dominated by any valid design so far
- iter_01 (parent iter_00): hypothesis: Convert the Kogge-Stone network to a Ling-style prefix: it computes pseudo-carries H[i:0] = g[i] | c[i-1], using the shifted transmit q[i] = t[i-1] as the propagate. Because g[i-1] implies t[i-1], the whole first prefix level becomes a plain OR (g[i] | g[i-1]) instead of an AND-OR. That should remov
  outcome: dominated; A = 129.276 (1.080 x A0), D = 466.25 ps (0.885 x D0), cells = 91; reason: valid and within the constraint, but no better than area iter_01, delay iter_00 in either area or delay
- iter_02 (parent iter_00): hypothesis: The parent's critical path starts at a primary input (b[1]) that is driven by a weak BUF_X1, and each input bit currently fans out to three separate functions (AND for g, OR for t, and an independent XOR for p, which ABC strashes into two more AND terms on a and b). Building the half-sum propagate f
  outcome: dominated; A = 126.882 (1.060 x A0), D = 440.49 ps (0.836 x D0), cells = 94; reason: valid and within the constraint, but no better than delay iter_00 in either area or delay
- iter_03 (parent iter_00): hypothesis: The critical path (b[1] -> ... -> sum[15], 11 stages) is dominated by the four serial radix-2 AND-OR prefix levels, where every level adds two logic levels (P&G then OR) on the late-arriving group generate. Replacing the last two radix-2 levels (span 4 and span 8) by a single valency-4 (radix-4) gra
  outcome: accepted; A = 119.168 (0.996 x A0), D = 474.45 ps (0.901 x D0), cells = 86; reason: passed every gate, meets the track constraint, not dominated by any valid design so far

## Valid designs from the other track (for context)
- area track iter_00: A = 121.828, D = 504.13 ps; The dense Kogge-Stone network uses 49 black prefix cells, and most of the 95 mapped cells come from it (the AOI/OAI/NAND/NOR/OR cells, not the 27 XOR/XNOR sum a
- area track iter_01: A = 123.690, D = 463.52 ps; Most of the parent's non-XOR area is still the 17 black (BigCircle) cells. Most of them sit in the dense Kogge-Stone tree that runs over the 8 odd-bit positions
- area track iter_02: A = 120.232, D = 492.84 ps; The parent still spends 17 prefix cells (14 of them black, each with an extra P-AND) on the dense Kogge-Stone tree over the 8 odd positions, and it has about 75
- area track iter_03: A = 123.690, D = 463.52 ps; The span-4/span-8 stage over bits 3, 7, 11, 15 is still a small dense Kogge-Stone (gc3_7, bc3_11, bc3_15 + gc4_11, gc4_15 = 5 cells, 2 of them black), even thou
- area track iter_04: A = 119.434, D = 477.49 ps; The carry-out G[15:0] is only used by `cout` (sum[15] uses c[14]), yet the parent spends a dedicated four-cell column on it (bc1_15, bc2_15, bc3_15, gc4_15: thr

## Rules
Architecture-preserving track (Kogge-Stone family parallel prefix). REQUIRED to keep:
- bitwise generate/propagate pre-processing per bit;
- a parallel-prefix network of prefix-operator cells (module names containing `Circle`, `Prefix`,
  `Black` or `Gray`) computing every carry G[i:0]; at least 15 prefix-operator instances;
- XOR post-processing sum[i] = p[i] ^ carry-into-bit-i.
ALLOWED: replace cells whose group-propagate output is never used by generate-only ("gray") cells,
remove logic that cannot affect the outputs, change prefix-node placement or sparsity (e.g. sparse
Kogge-Stone, or a Han-Carlson-like arrangement), change how levels share nodes, change how the final
carries are taken, rewrite cell equations with bitwise operators. Not allowed: a ripple carry chain.

FORBIDDEN in every candidate: the arithmetic operators + - * on data signals (index arithmetic inside
part-selects is fine); `always`, `initial`, `reg`, clocks, registers, latches, pipelining, delays (#),
system tasks; any change to the top-module name, port names, directions or widths; an extra carry-in;
anything that changes the result {cout, sum} = a + b (unsigned 16-bit, no carry-in).

Every candidate is rejected unless it compiles with iverilog -Wall, passes the fixed 1,000+-vector
regression, and is proven formally equivalent to the baseline by Yosys (equiv_simple, ports only).

## Parent RTL (iter_00)
```verilog
module Square(input Ai, input Bi, output G, output P, output T);
  assign G = Ai & Bi;   // generate
  assign P = Ai ^ Bi;   // half-sum propagate (used only for the sum XOR)
  assign T = Ai | Bi;   // transmit (used in the prefix network; valid because cin = 0 and G implies T)
endmodule

module BigCircle(input Gi, input Pi, input GiPrev, input PiPrev, output G, output P);
  wire e;
  assign e = Pi & GiPrev;
  assign G = Gi | e;
  assign P = Pi & PiPrev;
endmodule

module SmallCircle(input Gi, output Ci);
  assign Ci = Gi;
endmodule

module Triangle(input Pi, input CiPrev, output Si);
  assign Si = Pi ^ CiPrev;
endmodule

module KSA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  wire cin = 1'b0;
  wire [15:0] g, p, t, c;
  wire [15:1] g1, p1;
  wire [15:2] g2, p2;
  wire [15:4] g3, p3;
  wire [15:8] g4, p4;

  // Squares
  Square sq0 (.Ai(a[0]),  .Bi(b[0]),  .G(g[0]),  .P(p[0]),  .T(t[0]));
  Square sq1 (.Ai(a[1]),  .Bi(b[1]),  .G(g[1]),  .P(p[1]),  .T(t[1]));
  Square sq2 (.Ai(a[2]),  .Bi(b[2]),  .G(g[2]),  .P(p[2]),  .T(t[2]));
  Square sq3 (.Ai(a[3]),  .Bi(b[3]),  .G(g[3]),  .P(p[3]),  .T(t[3]));
  Square sq4 (.Ai(a[4]),  .Bi(b[4]),  .G(g[4]),  .P(p[4]),  .T(t[4]));
  Square sq5 (.Ai(a[5]),  .Bi(b[5]),  .G(g[5]),  .P(p[5]),  .T(t[5]));
  Square sq6 (.Ai(a[6]),  .Bi(b[6]),  .G(g[6]),  .P(p[6]),  .T(t[6]));
  Square sq7 (.Ai(a[7]),  .Bi(b[7]),  .G(g[7]),  .P(p[7]),  .T(t[7]));
  Square sq8 (.Ai(a[8]),  .Bi(b[8]),  .G(g[8]),  .P(p[8]),  .T(t[8]));
  Square sq9 (.Ai(a[9]),  .Bi(b[9]),  .G(g[9]),  .P(p[9]),  .T(t[9]));
  Square sq10(.Ai(a[10]), .Bi(b[10]), .G(g[10]), .P(p[10]), .T(t[10]));
  Square sq11(.Ai(a[11]), .Bi(b[11]), .G(g[11]), .P(p[11]), .T(t[11]));
  Square sq12(.Ai(a[12]), .Bi(b[12]), .G(g[12]), .P(p[12]), .T(t[12]));
  Square sq13(.Ai(a[13]), .Bi(b[13]), .G(g[13]), .P(p[13]), .T(t[13]));
  Square sq14(.Ai(a[14]), .Bi(b[14]), .G(g[14]), .P(p[14]), .T(t[14]));
  Square sq15(.Ai(a[15]), .Bi(b[15]), .G(g[15]), .P(p[15]), .T(t[15]));

  // Level 1 (d=1) -- prefix network driven by transmit t = a | b
  BigCircle bc1_1 (.Gi(g[1]),  .Pi(t[1]),  .GiPrev(g[0]),  .PiPrev(t[0]),  .G(g1[1]),  .P(p1[1]));
  BigCircle bc1_2 (.Gi(g[2]),  .Pi(t[2]),  .GiPrev(g[1]),  .PiPrev(t[1]),  .G(g1[2]),  .P(p1[2]));
  BigCircle bc1_3 (.Gi(g[3]),  .Pi(t[3]),  .GiPrev(g[2]),  .PiPrev(t[2]),  .G(g1[3]),  .P(p1[3]));
  BigCircle bc1_4 (.Gi(g[4]),  .Pi(t[4]),  .GiPrev(g[3]),  .PiPrev(t[3]),  .G(g1[4]),  .P(p1[4]));
  BigCircle bc1_5 (.Gi(g[5]),  .Pi(t[5]),  .GiPrev(g[4]),  .PiPrev(t[4]),  .G(g1[5]),  .P(p1[5]));
  BigCircle bc1_6 (.Gi(g[6]),  .Pi(t[6]),  .GiPrev(g[5]),  .PiPrev(t[5]),  .G(g1[6]),  .P(p1[6]));
  BigCircle bc1_7 (.Gi(g[7]),  .Pi(t[7]),  .GiPrev(g[6]),  .PiPrev(t[6]),  .G(g1[7]),  .P(p1[7]));
  BigCircle bc1_8 (.Gi(g[8]),  .Pi(t[8]),  .GiPrev(g[7]),  .PiPrev(t[7]),  .G(g1[8]),  .P(p1[8]));
  BigCircle bc1_9 (.Gi(g[9]),  .Pi(t[9]),  .GiPrev(g[8]),  .PiPrev(t[8]),  .G(g1[9]),  .P(p1[9]));
  BigCircle bc1_10(.Gi(g[10]), .Pi(t[10]), .GiPrev(g[9]),  .PiPrev(t[9]),  .G(g1[10]), .P(p1[10]));
  BigCircle bc1_11(.Gi(g[11]), .Pi(t[11]), .GiPrev(g[10]), .PiPrev(t[10]), .G(g1[11]), .P(p1[11]));
  BigCircle bc1_12(.Gi(g[12]), .Pi(t[12]), .GiPrev(g[11]), .PiPrev(t[11]), .G(g1[12]), .P(p1[12]));
  BigCircle bc1_13(.Gi(g[13]), .Pi(t[13]), .GiPrev(g[12]), .PiPrev(t[12]), .G(g1[13]), .P(p1[13]));
  BigCircle bc1_14(.Gi(g[14]), .Pi(t[14]), .GiPrev(g[13]), .PiPrev(t[13]), .G(g1[14]), .P(p1[14]));
  BigCircle bc1_15(.Gi(g[15]), .Pi(t[15]), .GiPrev(g[14]), .PiPrev(t[14]), .G(g1[15]), .P(p1[15]));

  // Level 2 (d=2)
  BigCircle bc2_2 (.Gi(g1[2]),  .Pi(p1[2]),  .GiPrev(g[0]),   .PiPrev(t[0]),   .G(g2[2]),  .P(p2[2]));
  BigCircle bc2_3 (.Gi(g1[3]),  .Pi(p1[3]),  .GiPrev(g1[1]),  .PiPrev(p1[1]),  .G(g2[3]),  .P(p2[3]));
  BigCircle bc2_4 (.Gi(g1[4]),  .Pi(p1[4]),  .GiPrev(g1[2]),  .PiPrev(p1[2]),  .G(g2[4]),  .P(p2[4]));
  BigCircle bc2_5 (.Gi(g1[5]),  .Pi(p1[5]),  .GiPrev(g1[3]),  .PiPrev(p1[3]),  .G(g2[5]),  .P(p2[5]));
  BigCircle bc2_6 (.Gi(g1[6]),  .Pi(p1[6]),  .GiPrev(g1[4]),  .PiPrev(p1[4]),  .G(g2[6]),  .P(p2[6]));
  BigCircle bc2_7 (.Gi(g1[7]),  .Pi(p1[7]),  .GiPrev(g1[5]),  .PiPrev(p1[5]),  .G(g2[7]),  .P(p2[7]));
  BigCircle bc2_8 (.Gi(g1[8]),  .Pi(p1[8]),  .GiPrev(g1[6]),  .PiPrev(p1[6]),  .G(g2[8]),  .P(p2[8]));
  BigCircle bc2_9 (.Gi(g1[9]),  .Pi(p1[9]),  .GiPrev(g1[7]),  .PiPrev(p1[7]),  .G(g2[9]),  .P(p2[9]));
  BigCircle bc2_10(.Gi(g1[10]), .Pi(p1[10]), .GiPrev(g1[8]),  .PiPrev(p1[8]),  .G(g2[10]), .P(p2[10]));
  BigCircle bc2_11(.Gi(g1[11]), .Pi(p1[11]), .GiPrev(g1[9]),  .PiPrev(p1[9]),  .G(g2[11]), .P(p2[11]));
  BigCircle bc2_12(.Gi(g1[12]), .Pi(p1[12]), .GiPrev(g1[10]), .PiPrev(p1[10]), .G(g2[12]), .P(p2[12]));
  BigCircle bc2_13(.Gi(g1[13]), .Pi(p1[13]), .GiPrev(g1[11]), .PiPrev(p1[11]), .G(g2[13]), .P(p2[13]));
  BigCircle bc2_14(.Gi(g1[14]), .Pi(p1[14]), .GiPrev(g1[12]), .PiPrev(p1[12]), .G(g2[14]), .P(p2[14]));
  BigCircle bc2_15(.Gi(g1[15]), .Pi(p1[15]), .GiPrev(g1[13]), .PiPrev(p1[13]), .G(g2[15]), .P(p2[15]));

  // Level 3 (d=4)
  BigCircle bc3_4 (.Gi(g2[4]),  .Pi(p2[4]),  .GiPrev(g[0]),   .PiPrev(t[0]),   .G(g3[4]),  .P(p3[4]));
  BigCircle bc3_5 (.Gi(g2[5]),  .Pi(p2[5]),  .GiPrev(g1[1]),  .PiPrev(p1[1]),  .G(g3[5]),  .P(p3[5]));
  BigCircle bc3_6 (.Gi(g2[6]),  .Pi(p2[6]),  .GiPrev(g2[2]),  .PiPrev(p2[2]),  .G(g3[6]),  .P(p3[6]));
  BigCircle bc3_7 (.Gi(g2[7]),  .Pi(p2[7]),  .GiPrev(g2[3]),  .PiPrev(p2[3]),  .G(g3[7]),  .P(p3[7]));
  BigCircle bc3_8 (.Gi(g2[8]),  .Pi(p2[8]),  .GiPrev(g2[4]),  .PiPrev(p2[4]),  .G(g3[8]),  .P(p3[8]));
  BigCircle bc3_9 (.Gi(g2[9]),  .Pi(p2[9]),  .GiPrev(g2[5]),  .PiPrev(p2[5]),  .G(g3[9]),  .P(p3[9]));
  BigCircle bc3_10(.Gi(g2[10]), .Pi(p2[10]), .GiPrev(g2[6]),  .PiPrev(p2[6]),  .G(g3[10]), .P(p3[10]));
  BigCircle bc3_11(.Gi(g2[11]), .Pi(p2[11]), .GiPrev(g2[7]),  .PiPrev(p2[7]),  .G(g3[11]), .P(p3[11]));
  BigCircle bc3_12(.Gi(g2[12]), .Pi(p2[12]), .GiPrev(g2[8]),  .PiPrev(p2[8]),  .G(g3[12]), .P(p3[12]));
  BigCircle bc3_13(.Gi(g2[13]), .Pi(p2[13]), .GiPrev(g2[9]),  .PiPrev(p2[9]),  .G(g3[13]), .P(p3[13]));
  BigCircle bc3_14(.Gi(g2[14]), .Pi(p2[14]), .GiPrev(g2[10]), .PiPrev(p2[10]), .G(g3[14]), .P(p3[14]));
  BigCircle bc3_15(.Gi(g2[15]), .Pi(p2[15]), .GiPrev(g2[11]), .PiPrev(p2[11]), .G(g3[15]), .P(p3[15]));

  // Level 4 (d=8)
  BigCircle bc4_8 (.Gi(g3[8]),  .Pi(p3[8]),  .GiPrev(g[0]),   .PiPrev(t[0]),   .G(g4[8]),  .P(p4[8]));
  BigCircle bc4_9 (.Gi(g3[9]),  .Pi(p3[9]),  .GiPrev(g1[1]),  .PiPrev(p1[1]),  .G(g4[9]),  .P(p4[9]));
  BigCircle bc4_10(.Gi(g3[10]), .Pi(p3[10]), .GiPrev(g2[2]),  .PiPrev(p2[2]),  .G(g4[10]), .P(p4[10]));
  BigCircle bc4_11(.Gi(g3[11]), .Pi(p3[11]), .GiPrev(g2[3]),  .PiPrev(p2[3]),  .G(g4[11]), .P(p4[11]));
  BigCircle bc4_12(.Gi(g3[12]), .Pi(p3[12]), .GiPrev(g3[4]),  .PiPrev(p3[4]),  .G(g4[12]), .P(p4[12]));
  BigCircle bc4_13(.Gi(g3[13]), .Pi(p3[13]), .GiPrev(g3[5]),  .PiPrev(p3[5]),  .G(g4[13]), .P(p4[13]));
  BigCircle bc4_14(.Gi(g3[14]), .Pi(p3[14]), .GiPrev(g3[6]),  .PiPrev(p3[6]),  .G(g4[14]), .P(p4[14]));
  BigCircle bc4_15(.Gi(g3[15]), .Pi(p3[15]), .GiPrev(g3[7]),  .PiPrev(p3[7]),  .G(g4[15]), .P(p4[15]));

  // Small circles (carry out of each bit)
  SmallCircle sc0 (.Gi(g[0]),   .Ci(c[0]));
  SmallCircle sc1 (.Gi(g1[1]),  .Ci(c[1]));
  SmallCircle sc2 (.Gi(g2[2]),  .Ci(c[2]));
  SmallCircle sc3 (.Gi(g2[3]),  .Ci(c[3]));
  SmallCircle sc4 (.Gi(g3[4]),  .Ci(c[4]));
  SmallCircle sc5 (.Gi(g3[5]),  .Ci(c[5]));
  SmallCircle sc6 (.Gi(g3[6]),  .Ci(c[6]));
  SmallCircle sc7 (.Gi(g3[7]),  .Ci(c[7]));
  SmallCircle sc8 (.Gi(g4[8]),  .Ci(c[8]));
  SmallCircle sc9 (.Gi(g4[9]),  .Ci(c[9]));
  SmallCircle sc10(.Gi(g4[10]), .Ci(c[10]));
  SmallCircle sc11(.Gi(g4[11]), .Ci(c[11]));
  SmallCircle sc12(.Gi(g4[12]), .Ci(c[12]));
  SmallCircle sc13(.Gi(g4[13]), .Ci(c[13]));
  SmallCircle sc14(.Gi(g4[14]), .Ci(c[14]));
  SmallCircle sc15(.Gi(g4[15]), .Ci(c[15]));

  // Triangles (sum bits) -- still use the XOR propagate p
  Triangle tr0 (.Pi(p[0]),  .CiPrev(cin),   .Si(sum[0]));
  Triangle tr1 (.Pi(p[1]),  .CiPrev(c[0]),  .Si(sum[1]));
  Triangle tr2 (.Pi(p[2]),  .CiPrev(c[1]),  .Si(sum[2]));
  Triangle tr3 (.Pi(p[3]),  .CiPrev(c[2]),  .Si(sum[3]));
  Triangle tr4 (.Pi(p[4]),  .CiPrev(c[3]),  .Si(sum[4]));
  Triangle tr5 (.Pi(p[5]),  .CiPrev(c[4]),  .Si(sum[5]));
  Triangle tr6 (.Pi(p[6]),  .CiPrev(c[5]),  .Si(sum[6]));
  Triangle tr7 (.Pi(p[7]),  .CiPrev(c[6]),  .Si(sum[7]));
  Triangle tr8 (.Pi(p[8]),  .CiPrev(c[7]),  .Si(sum[8]));
  Triangle tr9 (.Pi(p[9]),  .CiPrev(c[8]),  .Si(sum[9]));
  Triangle tr10(.Pi(p[10]), .CiPrev(c[9]),  .Si(sum[10]));
  Triangle tr11(.Pi(p[11]), .CiPrev(c[10]), .Si(sum[11]));
  Triangle tr12(.Pi(p[12]), .CiPrev(c[11]), .Si(sum[12]));
  Triangle tr13(.Pi(p[13]), .CiPrev(c[12]), .Si(sum[13]));
  Triangle tr14(.Pi(p[14]), .CiPrev(c[13]), .Si(sum[14]));
  Triangle tr15(.Pi(p[15]), .CiPrev(c[14]), .Si(sum[15]));

  assign cout = c[15];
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
