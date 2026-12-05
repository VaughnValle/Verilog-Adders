## system

You are an expert digital design engineer. You write synthesizable, structural Verilog-2005 that follows a natural-language hardware specification exactly.

## user

The Verilog below was generated from the specification but failed ARCHITECTURE AUDIT (forbidden constructs and conformance to the specification).

=== SPECIFICATION (adder16_spec.md) ===
# 16-bit Kogge–Stone Adder (`KSA16`) — natural-language specification

## 1. Purpose

`KSA16` adds two unsigned 16-bit operands. Once the combinational logic settles, `sum[15:0]` holds the low 16 bits of `a + b`, and `cout` holds bit 16.

## 2. Architecture to preserve

I’d keep four Kogge–Stone prefix levels with distances 1, 2, 4, and 8. At distance `d`, every bit `i` from `d` through 15 gets one `BigCircle`. It combines the upper group ending at `i` with the lower group ending at `i-d`. That gives 15, 14, 12, and 8 nodes, respectively. The RTL must preserve those connections. A ripple chain, flat CLA with wide AND terms, or different prefix tree would violate the spec even if it passed every arithmetic test.

## 3. Top-level interface (module name, ports, directions, widths, carry-in policy)

There’s no external carry-in. I’d keep `wire cin = 1'b0;` and connect it to `tr0.CiPrev`. That keeps bit 0 wired through a `Triangle` like every other sum bit. I’d expect Covered to report that `cin` never toggles.

## 4. Hierarchy: required submodules and instance pattern

There are five module types. `KSA16` is the single top module and directly instantiates all four leaf types. I’d keep the source’s port names and use named port connections. All leaf ports are one bit wide.

I’d write out every instance explicitly, including all 49 `BigCircle`s. With names like `bc4_9`, I can go straight to level 4, bit 9 and check exactly which lower pair it uses. That’s the connection most likely to get lost in a `generate` loop.

## 5. Internal signals and naming

The index is always the bit where the group ends. For a node at level k, bit i, let `d = 2^(k-1)` and `j = i-d`. For each input pair, start at level k-1 and work backward until there’s a node at that bit. Use bit `i` for the upper pair (`Gi`, `Pi`) and bit `j` for the lower pair (`GiPrev`, `PiPrev`). If no earlier level has a node there, use the raw `Square` pair `g`, `p` at that bit.

Each `sc<i>` takes the completed generate for `[i:0]` and drives `c[i]`. The sources in bit order are `g[0]`, `g1[1]`, `g2[3:2]`, `g3[7:4]`, and `g4[15:8]`. Each `tr<i>` takes the original `p[i]` and the carry into bit `i`: `cin` for bit 0 and `c[i-1]` for bits 1–15. The final connection is `assign cout = c[15];`

## 6. Scaling rule (8 → 16 bits)

Going from 8 to 16 bits adds a fourth prefix level. The distances go from `1, 2, 4` to `1, 2, 4, 8`, and the node counts go from `7, 6, 4` to `15, 14, 12, 8`. The leaf equations stay the same. I’d name each node by its level and bit, so `bc4_15` produces `g4[15]` and `p4[15]`. The final carry path is `g4[15] → sc15 → c[15] → cout`.

## 7. Stage / block / level equations and instantiation

For `bc<k>_<i>`, let `d = 2^(k-1)`. The upper pair `Gi, Pi` comes from bit `i`, and the lower pair `GiPrev, PiPrev` comes from bit `i-d`, using the most recent available level from §5. Writing `gk[i]` and `pk[i]` for the node’s output wires, the equations are:

I’d check three things in the generated RTL:

1. There are exactly 49 explicit `BigCircle` instances, with one at every bit from `d` through `15` at each level.
2. Every node joins two adjacent spans with no gap or overlap. The higher span connects to `Gi, Pi`.
3. At level 4, the lower span for bit `i` is `[i-8:0]`. For example, `bc4_8` takes raw bit 0, `bc4_9` takes `[1:0]` from level 1, and `bc4_15` takes `[7:0]` from level 3.

## 8. Sum and carry-out

`tr0` through `tr15` are the only drivers of `sum`. Each `tr<i>` uses the original `p[i]` and the carry into that bit: `cin` for bit 0 and `c[i-1]` for bits 1–15. `sc15` drives `c[15]`, and `assign cout = c[15];` drives the output.

## 9. Implementation constraints and forbidden shortcuts

* Use Verilog-2001, bitwise `assign` equations in the leaf cells, and explicit instances with named ports. Keep the `cin` tie-off and the final `cout` assignment.
* Use the separate one-dimensional vectors from §5. I’d forbid 2-D arrays and pass-through copies between levels. For example, `g2[1]` is outside the declared range `[15:2]`. A node that needs `[1:0]` must read `g1[1], p1[1]` directly.
* No `+`, `always`, `initial`, `generate` loops, instance arrays, gate primitives, or delays in the DUT. Keep all 49 `BigCircle` instances and connect both outputs of each one.
* No ripple or carry-skip chain, carry-select blocks, or flat CLA with wide AND terms. Brent–Kung, Sklansky, and Han–Carlson trees are also excluded because their node placement differs from §7.

## 10. Verification assumptions

Every pair of unsigned 16-bit binary inputs is legal. The testbench drives `a` and `b`, waits for the combinational logic to settle, then checks `{cout, sum}` against `{1'b0, a} + {1'b0, b}`. There’s no clock. Inputs containing `X` or `Z` are outside this arithmetic check.

**Nets I expect never to toggle**

* `cin` and its connected port `tr0.CiPrev` stay at `0` after initialization because `cin` is tied to `1'b0`.

**Nets that can toggle but cannot affect `sum` or `cout`**

* Level 1: `p1[1]`
* Level 2: `p2[3:2]`
* Level 3: `p3[7:4]`
* Level 4: `p4[15:8]`

These 15 entries are the group propagates for spans that already reach bit 0. They can all go high with `a = 16'hFFFF` and `b = 16'h0000`. Since `cin = 0`, each completed span’s `G` alone determines its carry. If a later node reads one of these `P` values, it feeds `PiPrev`, which can only change another group `P`.

=== END SPECIFICATION ===

=== CURRENT RTL (rtl_iter_0.v) ===
```verilog
module Square(input a, input b, output g, output p);
  assign g = a & b;
  assign p = a ^ b;
endmodule

module BigCircle(input Gi, input Pi, input GiPrev, input PiPrev, output Go, output Po);
  assign Go = Gi | (Pi & GiPrev);
  assign Po = Pi & PiPrev;
endmodule

module SmallCircle(input Gi, output Co);
  assign Co = Gi;
endmodule

module Triangle(input Pi, input CiPrev, output Sum);
  assign Sum = Pi ^ CiPrev;
endmodule

module KSA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  wire cin = 1'b0;
  wire [15:0] g, p;
  wire [15:1] g1, p1;
  wire [15:2] g2, p2;
  wire [15:4] g3, p3;
  wire [15:8] g4, p4;
  wire [15:0] c;

  // Squares
  Square sq0 (.a(a[0]),  .b(b[0]),  .g(g[0]),  .p(p[0]));
  Square sq1 (.a(a[1]),  .b(b[1]),  .g(g[1]),  .p(p[1]));
  Square sq2 (.a(a[2]),  .b(b[2]),  .g(g[2]),  .p(p[2]));
  Square sq3 (.a(a[3]),  .b(b[3]),  .g(g[3]),  .p(p[3]));
  Square sq4 (.a(a[4]),  .b(b[4]),  .g(g[4]),  .p(p[4]));
  Square sq5 (.a(a[5]),  .b(b[5]),  .g(g[5]),  .p(p[5]));
  Square sq6 (.a(a[6]),  .b(b[6]),  .g(g[6]),  .p(p[6]));
  Square sq7 (.a(a[7]),  .b(b[7]),  .g(g[7]),  .p(p[7]));
  Square sq8 (.a(a[8]),  .b(b[8]),  .g(g[8]),  .p(p[8]));
  Square sq9 (.a(a[9]),  .b(b[9]),  .g(g[9]),  .p(p[9]));
  Square sq10(.a(a[10]), .b(b[10]), .g(g[10]), .p(p[10]));
  Square sq11(.a(a[11]), .b(b[11]), .g(g[11]), .p(p[11]));
  Square sq12(.a(a[12]), .b(b[12]), .g(g[12]), .p(p[12]));
  Square sq13(.a(a[13]), .b(b[13]), .g(g[13]), .p(p[13]));
  Square sq14(.a(a[14]), .b(b[14]), .g(g[14]), .p(p[14]));
  Square sq15(.a(a[15]), .b(b[15]), .g(g[15]), .p(p[15]));

  // Level 1 (d=1): 15 nodes
  BigCircle bc1_1 (.Gi(g[1]),  .Pi(p[1]),  .GiPrev(g[0]),  .PiPrev(p[0]),  .Go(g1[1]),  .Po(p1[1]));
  BigCircle bc1_2 (.Gi(g[2]),  .Pi(p[2]),  .GiPrev(g[1]),  .PiPrev(p[1]),  .Go(g1[2]),  .Po(p1[2]));
  BigCircle bc1_3 (.Gi(g[3]),  .Pi(p[3]),  .GiPrev(g[2]),  .PiPrev(p[2]),  .Go(g1[3]),  .Po(p1[3]));
  BigCircle bc1_4 (.Gi(g[4]),  .Pi(p[4]),  .GiPrev(g[3]),  .PiPrev(p[3]),  .Go(g1[4]),  .Po(p1[4]));
  BigCircle bc1_5 (.Gi(g[5]),  .Pi(p[5]),  .GiPrev(g[4]),  .PiPrev(p[4]),  .Go(g1[5]),  .Po(p1[5]));
  BigCircle bc1_6 (.Gi(g[6]),  .Pi(p[6]),  .GiPrev(g[5]),  .PiPrev(p[5]),  .Go(g1[6]),  .Po(p1[6]));
  BigCircle bc1_7 (.Gi(g[7]),  .Pi(p[7]),  .GiPrev(g[6]),  .PiPrev(p[6]),  .Go(g1[7]),  .Po(p1[7]));
  BigCircle bc1_8 (.Gi(g[8]),  .Pi(p[8]),  .GiPrev(g[7]),  .PiPrev(p[7]),  .Go(g1[8]),  .Po(p1[8]));
  BigCircle bc1_9 (.Gi(g[9]),  .Pi(p[9]),  .GiPrev(g[8]),  .PiPrev(p[8]),  .Go(g1[9]),  .Po(p1[9]));
  BigCircle bc1_10(.Gi(g[10]), .Pi(p[10]), .GiPrev(g[9]),  .PiPrev(p[9]),  .Go(g1[10]), .Po(p1[10]));
  BigCircle bc1_11(.Gi(g[11]), .Pi(p[11]), .GiPrev(g[10]), .PiPrev(p[10]), .Go(g1[11]), .Po(p1[11]));
  BigCircle bc1_12(.Gi(g[12]), .Pi(p[12]), .GiPrev(g[11]), .PiPrev(p[11]), .Go(g1[12]), .Po(p1[12]));
  BigCircle bc1_13(.Gi(g[13]), .Pi(p[13]), .GiPrev(g[12]), .PiPrev(p[12]), .Go(g1[13]), .Po(p1[13]));
  BigCircle bc1_14(.Gi(g[14]), .Pi(p[14]), .GiPrev(g[13]), .PiPrev(p[13]), .Go(g1[14]), .Po(p1[14]));
  BigCircle bc1_15(.Gi(g[15]), .Pi(p[15]), .GiPrev(g[14]), .PiPrev(p[14]), .Go(g1[15]), .Po(p1[15]));

  // Level 2 (d=2): 14 nodes
  BigCircle bc2_2 (.Gi(g1[2]),  .Pi(p1[2]),  .GiPrev(g[0]),   .PiPrev(p[0]),   .Go(g2[2]),  .Po(p2[2]));
  BigCircle bc2_3 (.Gi(g1[3]),  .Pi(p1[3]),  .GiPrev(g1[1]),  .PiPrev(p1[1]),  .Go(g2[3]),  .Po(p2[3]));
  BigCircle bc2_4 (.Gi(g1[4]),  .Pi(p1[4]),  .GiPrev(g1[2]),  .PiPrev(p1[2]),  .Go(g2[4]),  .Po(p2[4]));
  BigCircle bc2_5 (.Gi(g1[5]),  .Pi(p1[5]),  .GiPrev(g1[3]),  .PiPrev(p1[3]),  .Go(g2[5]),  .Po(p2[5]));
  BigCircle bc2_6 (.Gi(g1[6]),  .Pi(p1[6]),  .GiPrev(g1[4]),  .PiPrev(p1[4]),  .Go(g2[6]),  .Po(p2[6]));
  BigCircle bc2_7 (.Gi(g1[7]),  .Pi(p1[7]),  .GiPrev(g1[5]),  .PiPrev(p1[5]),  .Go(g2[7]),  .Po(p2[7]));
  BigCircle bc2_8 (.Gi(g1[8]),  .Pi(p1[8]),  .GiPrev(g1[6]),  .PiPrev(p1[6]),  .Go(g2[8]),  .Po(p2[8]));
  BigCircle bc2_9 (.Gi(g1[9]),  .Pi(p1[9]),  .GiPrev(g1[7]),  .PiPrev(p1[7]),  .Go(g2[9]),  .Po(p2[9]));
  BigCircle bc2_10(.Gi(g1[10]), .Pi(p1[10]), .GiPrev(g1[8]),  .PiPrev(p1[8]),  .Go(g2[10]), .Po(p2[10]));
  BigCircle bc2_11(.Gi(g1[11]), .Pi(p1[11]), .GiPrev(g1[9]),  .PiPrev(p1[9]),  .Go(g2[11]), .Po(p2[11]));
  BigCircle bc2_12(.Gi(g1[12]), .Pi(p1[12]), .GiPrev(g1[10]), .PiPrev(p1[10]), .Go(g2[12]), .Po(p2[12]));
  BigCircle bc2_13(.Gi(g1[13]), .Pi(p1[13]), .GiPrev(g1[11]), .PiPrev(p1[11]), .Go(g2[13]), .Po(p2[13]));
  BigCircle bc2_14(.Gi(g1[14]), .Pi(p1[14]), .GiPrev(g1[12]), .PiPrev(p1[12]), .Go(g2[14]), .Po(p2[14]));
  BigCircle bc2_15(.Gi(g1[15]), .Pi(p1[15]), .GiPrev(g1[13]), .PiPrev(p1[13]), .Go(g2[15]), .Po(p2[15]));

  // Level 3 (d=4): 12 nodes
  BigCircle bc3_4 (.Gi(g2[4]),  .Pi(p2[4]),  .GiPrev(g[0]),   .PiPrev(p[0]),   .Go(g3[4]),  .Po(p3[4]));
  BigCircle bc3_5 (.Gi(g2[5]),  .Pi(p2[5]),  .GiPrev(g1[1]),  .PiPrev(p1[1]),  .Go(g3[5]),  .Po(p3[5]));
  BigCircle bc3_6 (.Gi(g2[6]),  .Pi(p2[6]),  .GiPrev(g2[2]),  .PiPrev(p2[2]),  .Go(g3[6]),  .Po(p3[6]));
  BigCircle bc3_7 (.Gi(g2[7]),  .Pi(p2[7]),  .GiPrev(g2[3]),  .PiPrev(p2[3]),  .Go(g3[7]),  .Po(p3[7]));
  BigCircle bc3_8 (.Gi(g2[8]),  .Pi(p2[8]),  .GiPrev(g2[4]),  .PiPrev(p2[4]),  .Go(g3[8]),  .Po(p3[8]));
  BigCircle bc3_9 (.Gi(g2[9]),  .Pi(p2[9]),  .GiPrev(g2[5]),  .PiPrev(p2[5]),  .Go(g3[9]),  .Po(p3[9]));
  BigCircle bc3_10(.Gi(g2[10]), .Pi(p2[10]), .GiPrev(g2[6]),  .PiPrev(p2[6]),  .Go(g3[10]), .Po(p3[10]));
  BigCircle bc3_11(.Gi(g2[11]), .Pi(p2[11]), .GiPrev(g2[7]),  .PiPrev(p2[7]),  .Go(g3[11]), .Po(p3[11]));
  BigCircle bc3_12(.Gi(g2[12]), .Pi(p2[12]), .GiPrev(g2[8]),  .PiPrev(p2[8]),  .Go(g3[12]), .Po(p3[12]));
  BigCircle bc3_13(.Gi(g2[13]), .Pi(p2[13]), .GiPrev(g2[9]),  .PiPrev(p2[9]),  .Go(g3[13]), .Po(p3[13]));
  BigCircle bc3_14(.Gi(g2[14]), .Pi(p2[14]), .GiPrev(g2[10]), .PiPrev(p2[10]), .Go(g3[14]), .Po(p3[14]));
  BigCircle bc3_15(.Gi(g2[15]), .Pi(p2[15]), .GiPrev(g2[11]), .PiPrev(p2[11]), .Go(g3[15]), .Po(p3[15]));

  // Level 4 (d=8): 8 nodes
  BigCircle bc4_8 (.Gi(g3[8]),  .Pi(p3[8]),  .GiPrev(g[0]),  .PiPrev(p[0]),  .Go(g4[8]),  .Po(p4[8]));
  BigCircle bc4_9 (.Gi(g3[9]),  .Pi(p3[9]),  .GiPrev(g1[1]), .PiPrev(p1[1]), .Go(g4[9]),  .Po(p4[9]));
  BigCircle bc4_10(.Gi(g3[10]), .Pi(p3[10]), .GiPrev(g2[2]), .PiPrev(p2[2]), .Go(g4[10]), .Po(p4[10]));
  BigCircle bc4_11(.Gi(g3[11]), .Pi(p3[11]), .GiPrev(g2[3]), .PiPrev(p2[3]), .Go(g4[11]), .Po(p4[11]));
  BigCircle bc4_12(.Gi(g3[12]), .Pi(p3[12]), .GiPrev(g3[4]), .PiPrev(p3[4]), .Go(g4[12]), .Po(p4[12]));
  BigCircle bc4_13(.Gi(g3[13]), .Pi(p3[13]), .GiPrev(g3[5]), .PiPrev(p3[5]), .Go(g4[13]), .Po(p4[13]));
  BigCircle bc4_14(.Gi(g3[14]), .Pi(p3[14]), .GiPrev(g3[6]), .PiPrev(p3[6]), .Go(g4[14]), .Po(p4[14]));
  BigCircle bc4_15(.Gi(g3[15]), .Pi(p3[15]), .GiPrev(g3[7]), .PiPrev(p3[7]), .Go(g4[15]), .Po(p4[15]));

  // Carry sources
  SmallCircle sc0 (.Gi(g[0]),   .Co(c[0]));
  SmallCircle sc1 (.Gi(g1[1]),  .Co(c[1]));
  SmallCircle sc2 (.Gi(g2[2]),  .Co(c[2]));
  SmallCircle sc3 (.Gi(g2[3]),  .Co(c[3]));
  SmallCircle sc4 (.Gi(g3[4]),  .Co(c[4]));
  SmallCircle sc5 (.Gi(g3[5]),  .Co(c[5]));
  SmallCircle sc6 (.Gi(g3[6]),  .Co(c[6]));
  SmallCircle sc7 (.Gi(g3[7]),  .Co(c[7]));
  SmallCircle sc8 (.Gi(g4[8]),  .Co(c[8]));
  SmallCircle sc9 (.Gi(g4[9]),  .Co(c[9]));
  SmallCircle sc10(.Gi(g4[10]), .Co(c[10]));
  SmallCircle sc11(.Gi(g4[11]), .Co(c[11]));
  SmallCircle sc12(.Gi(g4[12]), .Co(c[12]));
  SmallCircle sc13(.Gi(g4[13]), .Co(c[13]));
  SmallCircle sc14(.Gi(g4[14]), .Co(c[14]));
  SmallCircle sc15(.Gi(g4[15]), .Co(c[15]));

  // Sum bits
  Triangle tr0 (.Pi(p[0]),  .CiPrev(cin),   .Sum(sum[0]));
  Triangle tr1 (.Pi(p[1]),  .CiPrev(c[0]),  .Sum(sum[1]));
  Triangle tr2 (.Pi(p[2]),  .CiPrev(c[1]),  .Sum(sum[2]));
  Triangle tr3 (.Pi(p[3]),  .CiPrev(c[2]),  .Sum(sum[3]));
  Triangle tr4 (.Pi(p[4]),  .CiPrev(c[3]),  .Sum(sum[4]));
  Triangle tr5 (.Pi(p[5]),  .CiPrev(c[4]),  .Sum(sum[5]));
  Triangle tr6 (.Pi(p[6]),  .CiPrev(c[5]),  .Sum(sum[6]));
  Triangle tr7 (.Pi(p[7]),  .CiPrev(c[6]),  .Sum(sum[7]));
  Triangle tr8 (.Pi(p[8]),  .CiPrev(c[7]),  .Sum(sum[8]));
  Triangle tr9 (.Pi(p[9]),  .CiPrev(c[8]),  .Sum(sum[9]));
  Triangle tr10(.Pi(p[10]), .CiPrev(c[9]),  .Sum(sum[10]));
  Triangle tr11(.Pi(p[11]), .CiPrev(c[10]), .Sum(sum[11]));
  Triangle tr12(.Pi(p[12]), .CiPrev(c[11]), .Sum(sum[12]));
  Triangle tr13(.Pi(p[13]), .CiPrev(c[12]), .Sum(sum[13]));
  Triangle tr14(.Pi(p[14]), .CiPrev(c[13]), .Sum(sum[14]));
  Triangle tr15(.Pi(p[15]), .CiPrev(c[14]), .Sum(sum[15]));

  assign cout = c[15];
endmodule
```

=== EXACT DIAGNOSTIC ===
```
SPEC CONFORMANCE: module `Square` ports are ['a', 'b', 'g', 'p'], spec says ['Ai', 'Bi', 'G', 'P']
SPEC CONFORMANCE: module `Square`: required equation `assign G = Ai & Bi;` not found
SPEC CONFORMANCE: module `Square`: required equation `assign P = Ai ^ Bi;` not found
SPEC CONFORMANCE: module `BigCircle` ports are ['Gi', 'GiPrev', 'Go', 'Pi', 'PiPrev', 'Po'], spec says ['G', 'Gi', 'GiPrev', 'P', 'Pi', 'PiPrev']
SPEC CONFORMANCE: module `BigCircle` lacks internal wire(s) ['e'] required by the spec
SPEC CONFORMANCE: module `BigCircle`: required equation `assign e = Pi & GiPrev;` not found
SPEC CONFORMANCE: module `BigCircle`: required equation `assign G = Gi | e;` not found
SPEC CONFORMANCE: module `BigCircle`: required equation `assign P = Pi & PiPrev;` not found
SPEC CONFORMANCE: module `SmallCircle` ports are ['Co', 'Gi'], spec says ['Ci', 'Gi']
SPEC CONFORMANCE: module `SmallCircle`: required equation `assign Ci = Gi;` not found
SPEC CONFORMANCE: module `Triangle` ports are ['CiPrev', 'Pi', 'Sum'], spec says ['CiPrev', 'Pi', 'Si']
SPEC CONFORMANCE: module `Triangle`: required equation `assign Si = Pi ^ CiPrev;` not found
SPEC CONFORMANCE: `bc1_1` connections are {'Gi': 'g[1]', 'Pi': 'p[1]', 'GiPrev': 'g[0]', 'PiPrev': 'p[0]', 'Go': 'g1[1]', 'Po': 'p1[1]'}, spec says {'G': 'g1[1]', 'P': 'p1[1]', 'Gi': 'g[1]', 'Pi': 'p[1]', 'GiPrev': 'g[0]', 'PiPrev': 'p[0]'}
SPEC CONFORMANCE: `bc1_2` connections are {'Gi': 'g[2]', 'Pi': 'p[2]', 'GiPrev': 'g[1]', 'PiPrev': 'p[1]', 'Go': 'g1[2]', 'Po': 'p1[2]'}, spec says {'G': 'g1[2]', 'P': 'p1[2]', 'Gi': 'g[2]', 'Pi': 'p[2]', 'GiPrev': 'g[1]', 'PiPrev': 'p[1]'}
SPEC CONFORMANCE: `bc1_3` connections are {'Gi': 'g[3]', 'Pi': 'p[3]', 'GiPrev': 'g[2]', 'PiPrev': 'p[2]', 'Go': 'g1[3]', 'Po': 'p1[3]'}, spec says {'G': 'g1[3]', 'P': 'p1[3]', 'Gi': 'g[3]', 'Pi': 'p[3]', 'GiPrev': 'g[2]', 'PiPrev': 'p[2]'}
SPEC CONFORMANCE: `bc1_4` connections are {'Gi': 'g[4]', 'Pi': 'p[4]', 'GiPrev': 'g[3]', 'PiPrev': 'p[3]', 'Go': 'g1[4]', 'Po': 'p1[4]'}, spec says {'G': 'g1[4]', 'P': 'p1[4]', 'Gi': 'g[4]', 'Pi': 'p[4]', 'GiPrev': 'g[3]', 'PiPrev': 'p[3]'}
SPEC CONFORMANCE: `bc1_5` connections are {'Gi': 'g[5]', 'Pi': 'p[5]', 'GiPrev': 'g[4]', 'PiPrev': 'p[4]', 'Go': 'g1[5]', 'Po': 'p1[5]'}, spec says {'G': 'g1[5]', 'P': 'p1[5]', 'Gi': 'g[5]', 'Pi': 'p[5]', 'GiPrev': 'g[4]', 'PiPrev': 'p[4]'}
SPEC CONFORMANCE: `bc1_6` connections are {'Gi': 'g[6]', 'Pi': 'p[6]', 'GiPrev': 'g[5]', 'PiPrev': 'p[5]', 'Go': 'g1[6]', 'Po': 'p1[6]'}, spec says {'G': 'g1[6]', 'P': 'p1[6]', 'Gi': 'g[6]', 'Pi': 'p[6]', 'GiPrev': 'g[5]', 'PiPrev': 'p[5]'}
SPEC CONFORMANCE: `bc1_7` connections are {'Gi': 'g[7]', 'Pi': 'p[7]', 'GiPrev': 'g[6]', 'PiPrev': 'p[6]', 'Go': 'g1[7]', 'Po': 'p1[7]'}, spec says {'G': 'g1[7]', 'P': 'p1[7]', 'Gi': 'g[7]', 'Pi': 'p[7]', 'GiPrev': 'g[6]', 'PiPrev': 'p[6]'}
SPEC CONFORMANCE: `bc1_8` connections are {'Gi': 'g[8]', 'Pi': 'p[8]', 'GiPrev': 'g[7]', 'PiPrev': 'p[7]', 'Go': 'g1[8]', 'Po': 'p1[8]'}, spec says {'G': 'g1[8]', 'P': 'p1[8]', 'Gi': 'g[8]', 'Pi': 'p[8]', 'GiPrev': 'g[7]', 'PiPrev': 'p[7]'}
SPEC CONFORMANCE: `bc1_9` connections are {'Gi': 'g[9]', 'Pi': 'p[9]', 'GiPrev': 'g[8]', 'PiPrev': 'p[8]', 'Go': 'g1[9]', 'Po': 'p1[9]'}, spec says {'G': 'g1[9]', 'P': 'p1[9]', 'Gi': 'g[9]', 'Pi': 'p[9]', 'GiPrev': 'g[8]', 'PiPrev': 'p[8]'}
SPEC CONFORMANCE: `bc1_10` connections are {'Gi': 'g[10]', 'Pi': 'p[10]', 'GiPrev': 'g[9]', 'PiPrev': 'p[9]', 'Go': 'g1[10]', 'Po': 'p1[10]'}, spec says {'G': 'g1[10]', 'P': 'p1[10]', 'Gi': 'g[10]', 'Pi': 'p[10]', 'GiPrev': 'g[9]', 'PiPrev': 'p[9]'}
SPEC CONFORMANCE: `bc1_11` connections are {'Gi': 'g[11]', 'Pi': 'p[11]', 'GiPrev': 'g[10]', 'PiPrev': 'p[10]', 'Go': 'g1[11]', 'Po': 'p1[11]'}, spec says {'G': 'g1[11]', 'P': 'p1[11]', 'Gi': 'g[11]', 'Pi': 'p[11]', 'GiPrev': 'g[10]', 'PiPrev': 'p[10]'}
SPEC CONFORMANCE: `bc1_12` connections are {'Gi': 'g[12]', 'Pi': 'p[12]', 'GiPrev': 'g[11]', 'PiPrev': 'p[11]', 'Go': 'g1[12]', 'Po': 'p1[12]'}, spec says {'G': 'g1[12]', 'P': 'p1[12]', 'Gi': 'g[12]', 'Pi': 'p[12]', 'GiPrev': 'g[11]', 'PiPrev': 'p[11]'}
SPEC CONFORMANCE: `bc1_13` connections are {'Gi': 'g[13]', 'Pi': 'p[13]', 'GiPrev': 'g[12]', 'PiPrev': 'p[12]', 'Go': 'g1[13]', 'Po': 'p1[13]'}, spec says {'G': 'g1[13]', 'P': 'p1[13]', 'Gi': 'g[13]', 'Pi': 'p[13]', 'GiPrev': 'g[12]', 'PiPrev': 'p[12]'}
SPEC CONFORMANCE: `bc1_14` connections are {'Gi': 'g[14]', 'Pi': 'p[14]', 'GiPrev': 'g[13]', 'PiPrev': 'p[13]', 'Go': 'g1[14]', 'Po': 'p1[14]'}, spec says {'G': 'g1[14]', 'P': 'p1[14]', 'Gi': 'g[14]', 'Pi': 'p[14]', 'GiPrev': 'g[13]', 'PiPrev': 'p[13]'}
SPEC CONFORMANCE: `bc1_15` connections are {'Gi': 'g[15]', 'Pi': 'p[15]', 'GiPrev': 'g[14]', 'PiPrev': 'p[14]', 'Go': 'g1[15]', 'Po': 'p1[15]'}, spec says {'G': 'g1[15]', 'P': 'p1[15]', 'Gi': 'g[15]', 'Pi': 'p[15]', 'GiPrev': 'g[14]', 'PiPrev': 'p[14]'}
SPEC CONFORMANCE: `bc2_2` connections are {'Gi': 'g1[2]', 'Pi': 'p1[2]', 'GiPrev': 'g[0]', 'PiPrev': 'p[0]', 'Go': 'g2[2]', 'Po': 'p2[2]'}, spec says {'G': 'g2[2]', 'P': 'p2[2]', 'Gi': 'g1[2]', 'Pi': 'p1[2]', 'GiPrev': 'g[0]', 'PiPrev': 'p[0]'}
SPEC CONFORMANCE: `bc2_3` connections are {'Gi': 'g1[3]', 'Pi': 'p1[3]', 'GiPrev': 'g1[1]', 'PiPrev': 'p1[1]', 'Go': 'g2[3]', 'Po': 'p2[3]'}, spec says {'G': 'g2[3]', 'P': 'p2[3]', 'Gi': 'g1[3]', 'Pi': 'p1[3]', 'GiPrev': 'g1[1]', 'PiPrev': 'p1[1]'}
SPEC CONFORMANCE: `bc2_4` connections are {'Gi': 'g1[4]', 'Pi': 'p1[4]', 'GiPrev': 'g1[2]', 'PiPrev': 'p1[2]', 'Go': 'g2[4]', 'Po': 'p2[4]'}, spec says {'G': 'g2[4]', 'P': 'p2[4]', 'Gi': 'g1[4]', 'Pi': 'p1[4]', 'GiPrev': 'g1[2]', 'PiPrev': 'p1[2]'}
SPEC CONFORMANCE: `bc2_5` connections are {'Gi': 'g1[5]', 'Pi': 'p1[5]', 'GiPrev': 'g1[3]', 'PiPrev': 'p1[3]', 'Go': 'g2[5]', 'Po': 'p2[5]'}, spec says {'G': 'g2[5]', 'P': 'p2[5]', 'Gi': 'g1[5]', 'Pi': 'p1[5]', 'GiPrev': 'g1[3]', 'PiPrev': 'p1[3]'}
SPEC CONFORMANCE: `bc2_6` connections are {'Gi': 'g1[6]', 'Pi': 'p1[6]', 'GiPrev': 'g1[4]', 'PiPrev': 'p1[4]', 'Go': 'g2[6]', 'Po': 'p2[6]'}, spec says {'G': 'g2[6]', 'P': 'p2[6]
```

Make a focused repair: change only what is needed to fix this diagnostic while preserving the specified architecture. The testbench is fixed and must not be worked around.

Interface constraints imposed by the verification environment (must hold exactly):
- Top-level module name: KSA16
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