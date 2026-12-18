You are acting as a plain LLM completion endpoint for a hardware-design experiment.
Rules: apart from reading this one file, do not read, search or run anything (no other files,
no simulation, no synthesis). Answer from your own knowledge only. Use exactly one Write call.
Write your complete answer to the request below, exactly as you would reply, to the file
/home/rosso/Documents/Verilog-Adders/HW/Project2/KSA/area_track/iter_04/attempt_0/response.md
Then reply with the single word DONE.

=== SYSTEM ===
You are an expert digital designer. You optimize structural, synthesizable Verilog adders for a Nangate45 standard-cell flow (Yosys + ABC). You propose exactly one explainable structural change at a time and never change the function.

=== USER ===
You are improving a verified 16-bit KSA adder (top module `KSA16`) using Yosys/ABC synthesis feedback.

## Active objective
AREA track: minimise mapped area A, subject to the hard constraint D <= 1.10 * D0 = 579.40 ps.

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
| parent (iter_02) | 120.232 | 492.84 | 77 | 1.004 | 0.936 |
| best valid in this track (iter_02) | 120.232 | 492.84 | 77 | 1.004 | 0.936 |

Parent mapped cell mix: {"AND2_X1": 6, "AND2_X4": 1, "AOI211_X1": 1, "AOI211_X2": 1, "AOI21_X1": 2, "AOI21_X4": 4, "NAND2_X1": 9, "NOR2_X1": 8, "NOR2_X2": 1, "OAI211_X2": 1, "OAI21_X1": 1, "OAI21_X2": 2, "OAI21_X4": 4, "OR2_X1": 4, "OR2_X2": 2, "XNOR2_X1": 20, "XNOR2_X2": 1, "XOR2_X1": 9}
Parent critical path: 16 cell stages on the critical path (NOR2_X2 -> OAI21_X2 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> OAI21_X4 -> AOI21_X4 -> AOI211_X2 -> AOI211_X1 -> OR2_X2 -> OAI21_X4 -> OAI211_X2 -> AND2_X4 -> XNOR2_X2); pi29 (\b [1]).  End-point = po2 (\tr15.Si).

## History of this track (most recent last)
- iter_00 (parent baseline): hypothesis: The dense Kogge-Stone network uses 49 black prefix cells, and most of the 95 mapped cells come from it (the AOI/OAI/NAND/NOR/OR cells, not the 27 XOR/XNOR sum and propagate cells). A Han-Carlson arrangement runs Kogge-Stone only on the odd bits and then adds one gray level for the even bits. That cu
  outcome: accepted; A = 121.828 (1.018 x A0), D = 504.13 ps (0.957 x D0), cells = 76; reason: passed every gate, meets the track constraint, not dominated by any valid design so far
- iter_01 (parent iter_00): hypothesis: Most of the parent's non-XOR area is still the 17 black (BigCircle) cells. Most of them sit in the dense Kogge-Stone tree that runs over the 8 odd-bit positions (levels 2-4: 7+6+4 = 17 prefix cells). If that inner 8-input Kogge-Stone is replaced by a Sklansky (divide-and-conquer) tree over the same 
  outcome: accepted; A = 123.690 (1.033 x A0), D = 463.52 ps (0.880 x D0), cells = 77; reason: passed every gate, meets the track constraint, not dominated by any valid design so far
- iter_02 (parent iter_00): hypothesis: The parent still spends 17 prefix cells (14 of them black, each with an extra P-AND) on the dense Kogge-Stone tree over the 8 odd positions, and it has about 75 ps of delay slack (504.13 ps vs the 579.40 ps limit). Applying the Han-Carlson idea a second time inside that odd-bit tree should cut it fr
  outcome: accepted; A = 120.232 (1.004 x A0), D = 492.84 ps (0.936 x D0), cells = 77; reason: passed every gate, meets the track constraint, not dominated by any valid design so far
- iter_03 (parent iter_02): hypothesis: The span-4/span-8 stage over bits 3, 7, 11, 15 is still a small dense Kogge-Stone (gc3_7, bc3_11, bc3_15 + gc4_11, gc4_15 = 5 cells, 2 of them black), even though G[11:0] can be formed directly as G[11:8] + P[11:8]·G[7:0] in one gray cell. Replacing that stage with a Brent-Kung up/down sweep (G[7:0]
  outcome: dominated; A = 123.690 (1.033 x A0), D = 463.52 ps (0.880 x D0), cells = 77; reason: valid and within the constraint, but no better than area iter_01 in either area or delay

## Valid designs from the other track (for context)
- delay track iter_00: A = 126.084, D = 438.36 ps; The critical path starts with an XOR2_X1 (b[2] -> XOR2_X1 -> AOI221_X2 -> ...), because the prefix network uses the XOR propagate p = a ^ b. Since the carry-in 
- delay track iter_01: A = 129.276, D = 466.25 ps; Convert the Kogge-Stone network to a Ling-style prefix: it computes pseudo-carries H[i:0] = g[i] | c[i-1], using the shifted transmit q[i] = t[i-1] as the propa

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

## Parent RTL (iter_02)
```verilog
module Square(input Ai, input Bi, output G, output P);
  assign G = Ai & Bi;
  assign P = Ai ^ Bi;
endmodule

module BigCircle(input Gi, input Pi, input GiPrev, input PiPrev, output G, output P);
  wire e;
  assign e = Pi & GiPrev;
  assign G = Gi | e;
  assign P = Pi & PiPrev;
endmodule

module GrayCircle(input Gi, input Pi, input GiPrev, output G);
  assign G = Gi | (Pi & GiPrev);
endmodule

module SmallCircle(input Gi, output Ci);
  assign Ci = Gi;
endmodule

module Triangle(input Pi, input CiPrev, output Si);
  assign Si = Pi ^ CiPrev;
endmodule

module KSA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  wire cin = 1'b0;
  wire [15:0] g, p, c;
  // Nested Han-Carlson intermediate group signals
  wire [15:1] g1, p1;   // level 1: G[i:i-1], odd i (g1[1] = G[1:0])
  wire [15:3] g2, p2;   // level 2: G[i:i-3], i in {3,7,11,15} (g2[3] = G[3:0])
  wire [15:7] g3, p3;   // level 3: G[i:i-7], i in {7,11,15} (g3[7] = G[7:0])
  wire [15:11] g4;      // level 4: G[i:0], i in {11,15}
  wire [13:5] g5;       // level 5: G[i:0], i in {5,9,13}
  wire [14:2] gf;       // level 6: G[i:0], even i

  // Squares (bitwise generate / propagate)
  Square sq0 (.Ai(a[0]),  .Bi(b[0]),  .G(g[0]),  .P(p[0]));
  Square sq1 (.Ai(a[1]),  .Bi(b[1]),  .G(g[1]),  .P(p[1]));
  Square sq2 (.Ai(a[2]),  .Bi(b[2]),  .G(g[2]),  .P(p[2]));
  Square sq3 (.Ai(a[3]),  .Bi(b[3]),  .G(g[3]),  .P(p[3]));
  Square sq4 (.Ai(a[4]),  .Bi(b[4]),  .G(g[4]),  .P(p[4]));
  Square sq5 (.Ai(a[5]),  .Bi(b[5]),  .G(g[5]),  .P(p[5]));
  Square sq6 (.Ai(a[6]),  .Bi(b[6]),  .G(g[6]),  .P(p[6]));
  Square sq7 (.Ai(a[7]),  .Bi(b[7]),  .G(g[7]),  .P(p[7]));
  Square sq8 (.Ai(a[8]),  .Bi(b[8]),  .G(g[8]),  .P(p[8]));
  Square sq9 (.Ai(a[9]),  .Bi(b[9]),  .G(g[9]),  .P(p[9]));
  Square sq10(.Ai(a[10]), .Bi(b[10]), .G(g[10]), .P(p[10]));
  Square sq11(.Ai(a[11]), .Bi(b[11]), .G(g[11]), .P(p[11]));
  Square sq12(.Ai(a[12]), .Bi(b[12]), .G(g[12]), .P(p[12]));
  Square sq13(.Ai(a[13]), .Bi(b[13]), .G(g[13]), .P(p[13]));
  Square sq14(.Ai(a[14]), .Bi(b[14]), .G(g[14]), .P(p[14]));
  Square sq15(.Ai(a[15]), .Bi(b[15]), .G(g[15]), .P(p[15]));

  // Level 1: odd bits combine with the even bit below
  GrayCircle gc1_1 (.Gi(g[1]),  .Pi(p[1]),  .GiPrev(g[0]),  .G(g1[1]));
  BigCircle  bc1_3 (.Gi(g[3]),  .Pi(p[3]),  .GiPrev(g[2]),  .PiPrev(p[2]),  .G(g1[3]),  .P(p1[3]));
  BigCircle  bc1_5 (.Gi(g[5]),  .Pi(p[5]),  .GiPrev(g[4]),  .PiPrev(p[4]),  .G(g1[5]),  .P(p1[5]));
  BigCircle  bc1_7 (.Gi(g[7]),  .Pi(p[7]),  .GiPrev(g[6]),  .PiPrev(p[6]),  .G(g1[7]),  .P(p1[7]));
  BigCircle  bc1_9 (.Gi(g[9]),  .Pi(p[9]),  .GiPrev(g[8]),  .PiPrev(p[8]),  .G(g1[9]),  .P(p1[9]));
  BigCircle  bc1_11(.Gi(g[11]), .Pi(p[11]), .GiPrev(g[10]), .PiPrev(p[10]), .G(g1[11]), .P(p1[11]));
  BigCircle  bc1_13(.Gi(g[13]), .Pi(p[13]), .GiPrev(g[12]), .PiPrev(p[12]), .G(g1[13]), .P(p1[13]));
  BigCircle  bc1_15(.Gi(g[15]), .Pi(p[15]), .GiPrev(g[14]), .PiPrev(p[14]), .G(g1[15]), .P(p1[15]));

  // Level 2: only bits 3, 7, 11, 15 combine with the odd bit two below
  GrayCircle gc2_3 (.Gi(g1[3]),  .Pi(p1[3]),  .GiPrev(g1[1]),  .G(g2[3]));
  BigCircle  bc2_7 (.Gi(g1[7]),  .Pi(p1[7]),  .GiPrev(g1[5]),  .PiPrev(p1[5]),  .G(g2[7]),  .P(p2[7]));
  BigCircle  bc2_11(.Gi(g1[11]), .Pi(p1[11]), .GiPrev(g1[9]),  .PiPrev(p1[9]),  .G(g2[11]), .P(p2[11]));
  BigCircle  bc2_15(.Gi(g1[15]), .Pi(p1[15]), .GiPrev(g1[13]), .PiPrev(p1[13]), .G(g2[15]), .P(p2[15]));

  // Level 3: Kogge-Stone over bits 3, 7, 11, 15 (span 4)
  GrayCircle gc3_7 (.Gi(g2[7]),  .Pi(p2[7]),  .GiPrev(g2[3]),  .G(g3[7]));
  BigCircle  bc3_11(.Gi(g2[11]), .Pi(p2[11]), .GiPrev(g2[7]),  .PiPrev(p2[7]),  .G(g3[11]), .P(p3[11]));
  BigCircle  bc3_15(.Gi(g2[15]), .Pi(p2[15]), .GiPrev(g2[11]), .PiPrev(p2[11]), .G(g3[15]), .P(p3[15]));

  // Level 4: Kogge-Stone over bits 3, 7, 11, 15 (span 8) -> complete G[11:0], G[15:0]
  GrayCircle gc4_11(.Gi(g3[11]), .Pi(p3[11]), .GiPrev(g2[3]),  .G(g4[11]));
  GrayCircle gc4_15(.Gi(g3[15]), .Pi(p3[15]), .GiPrev(g3[7]),  .G(g4[15]));

  // Level 5: remaining odd bits 5, 9, 13 take the completed carry two bits below
  GrayCircle gc5_5 (.Gi(g1[5]),  .Pi(p1[5]),  .GiPrev(g2[3]),  .G(g5[5]));
  GrayCircle gc5_9 (.Gi(g1[9]),  .Pi(p1[9]),  .GiPrev(g3[7]),  .G(g5[9]));
  GrayCircle gc5_13(.Gi(g1[13]), .Pi(p1[13]), .GiPrev(g4[11]), .G(g5[13]));

  // Level 6 (outer Han-Carlson): even bits take the completed odd carry below
  GrayCircle gc6_2 (.Gi(g[2]),  .Pi(p[2]),  .GiPrev(g1[1]),  .G(gf[2]));
  GrayCircle gc6_4 (.Gi(g[4]),  .Pi(p[4]),  .GiPrev(g2[3]),  .G(gf[4]));
  GrayCircle gc6_6 (.Gi(g[6]),  .Pi(p[6]),  .GiPrev(g5[5]),  .G(gf[6]));
  GrayCircle gc6_8 (.Gi(g[8]),  .Pi(p[8]),  .GiPrev(g3[7]),  .G(gf[8]));
  GrayCircle gc6_10(.Gi(g[10]), .Pi(p[10]), .GiPrev(g5[9]),  .G(gf[10]));
  GrayCircle gc6_12(.Gi(g[12]), .Pi(p[12]), .GiPrev(g4[11]), .G(gf[12]));
  GrayCircle gc6_14(.Gi(g[14]), .Pi(p[14]), .GiPrev(g5[13]), .G(gf[14]));

  // Small circles (carry out of each bit: c[i] = G[i:0])
  SmallCircle sc0 (.Gi(g[0]),   .Ci(c[0]));
  SmallCircle sc1 (.Gi(g1[1]),  .Ci(c[1]));
  SmallCircle sc2 (.Gi(gf[2]),  .Ci(c[2]));
  SmallCircle sc3 (.Gi(g2[3]),  .Ci(c[3]));
  SmallCircle sc4 (.Gi(gf[4]),  .Ci(c[4]));
  SmallCircle sc5 (.Gi(g5[5]),  .Ci(c[5]));
  SmallCircle sc6 (.Gi(gf[6]),  .Ci(c[6]));
  SmallCircle sc7 (.Gi(g3[7]),  .Ci(c[7]));
  SmallCircle sc8 (.Gi(gf[8]),  .Ci(c[8]));
  SmallCircle sc9 (.Gi(g5[9]),  .Ci(c[9]));
  SmallCircle sc10(.Gi(gf[10]), .Ci(c[10]));
  SmallCircle sc11(.Gi(g4[11]), .Ci(c[11]));
  SmallCircle sc12(.Gi(gf[12]), .Ci(c[12]));
  SmallCircle sc13(.Gi(g5[13]), .Ci(c[13]));
  SmallCircle sc14(.Gi(gf[14]), .Ci(c[14]));
  SmallCircle sc15(.Gi(g4[15]), .Ci(c[15]));

  // Triangles (sum bits)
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
