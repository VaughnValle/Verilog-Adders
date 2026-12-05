## system

You are a hardware verification engineer generating test stimulus for combinational adders. You never compute expected outputs; a separate golden model does.

## user

Generate between 15 and 25 test patterns for the 16-bit unsigned adder described below.
Inputs: a, b (16-bit). Outputs: sum (16-bit), cout. No carry-in. No coverage data is available yet.

=== DESIGN SPECIFICATION ===
# 16-bit Kogge–Stone Adder (`KSA16`) — natural-language specification

## 1. Purpose

`KSA16` adds two unsigned 16-bit operands. Once the combinational logic settles, `sum[15:0]` holds the low 16 bits of `a + b`, and `cout` holds bit 16.

## 2. Architecture to preserve

I’d keep four Kogge–Stone prefix levels with distances 1, 2, 4, and 8. At distance `d`, every bit `i` from `d` through 15 gets one `BigCircle`. It combines the upper group ending at `i` with the lower group ending at `i-d`. That gives 15, 14, 12, and 8 nodes, respectively. The RTL must preserve those connections. A ripple chain, flat CLA with wide AND terms, or different prefix tree would violate the spec even if it passed every arithmetic test.

## 3. Top-level interface (module name, ports, directions, widths, carry-in policy)

```verilog
module KSA16(output [15:0] sum, output cout, input [15:0] a, b);
```

There’s no external carry-in. I’d keep `wire cin = 1'b0;` and connect it to `tr0.CiPrev`. That keeps bit 0 wired through a `Triangle` like every other sum bit. I’d expect Covered to report that `cin` never toggles.

## 4. Hierarchy: required submodules and instance pattern

There are five module types. `KSA16` is the single top module and directly instantiates all four leaf types. I’d keep the source’s port names and use named port connections. All leaf ports are one bit wide.

| Module | Count and instance names | Inputs → outputs | Continuous assignments |
|---|---|---|---|
| `Square` | 16, `sq0`–`sq15` | `Ai`, `Bi` → `G`, `P` | `assign G = Ai & Bi; assign P = Ai ^ Bi;` |
| `BigCircle` | 49, `bc<level>_<bit>`, e.g. `bc4_15` | `Gi`, `Pi`, `GiPrev`, `PiPrev` → `G`, `P` | Declare `wire e;` then `assign e = Pi & GiPrev; assign G = Gi \| e; assign P = Pi & PiPrev;` |
| `SmallCircle` | 16, `sc0`–`sc15` | `Gi` → `Ci` | `assign Ci = Gi;` |
| `Triangle` | 16, `tr0`–`tr15` | `Pi`, `CiPrev` → `Si` | `assign Si = Pi ^ CiPrev;` |

I’d write out every instance explicitly, including all 49 `BigCircle`s. With names like `bc4_9`, I can go straight to level 4, bit 9 and check exactly which lower pair it uses. That’s the connection most likely to get lost in a `generate` loop.

## 5. Internal signals and naming

```verilog
wire cin = 1'b0;
wire [15:0] g, p, c;
wire [15:1] g1, p1;
wire [15:2] g2, p2;
wire [15:4] g3, p3;
wire [15:8] g4, p4;
```

The index is always the bit where the group ends. For a node at level k, bit i, let `d = 2^(k-1)` and `j = i-d`. For each input pair, start at level k-1 and work backward until there’s a node at that bit. Use bit `i` for the upper pair (`Gi`, `Pi`) and bit `j` for the lower pair (`GiPrev`, `PiPrev`). If no earlier level has a node there, use the raw `Square` pair `g`, `p` at that bit.

| Node | Upper pair `Gi`, `Pi` | Lower pair `GiPrev`, `PiPrev` | Lower span |
|---|---|---|---|
| `bc3_5` | `g2[5]`, `p2[5]` | `g1[1]`, `p1[1]` | `[1:0]` |
| `bc4_8` | `g3[8]`, `p3[8]` | `g[0]`, `p[0]` | `[0:0]` |
| `bc4_9` | `g3[9]`, `p3[9]` | `g1[1]`, `p1[1]` | `[1:0]` |
| `bc4_10` | `g3[10]`, `p3[10]` | `g2[2]`, `p2[2]` | `[2:0]` |
| `bc4_11` | `g3[11]`, `p3[11]` | `g2[3]`, `p2[3]` | `[3:0]` |

Each `sc<i>` takes the completed generate for `[i:0]` and drives `c[i]`. The sources in bit order are `g[0]`, `g1[1]`, `g2[3:2]`, `g3[7:4]`, and `g4[15:8]`. Each `tr<i>` takes the original `p[i]` and the carry into bit `i`: `cin` for bit 0 and `c[i-1]` for bits 1–15. The final connection is `assign cout = c[15];`

## 6. Scaling rule (8 → 16 bits)

Going from 8 to 16 bits adds a fourth prefix level. The distances go from `1, 2, 4` to `1, 2, 4, 8`, and the node counts go from `7, 6, 4` to `15, 14, 12, 8`. The leaf equations stay the same. I’d name each node by its level and bit, so `bc4_15` produces `g4[15]` and `p4[15]`. The final carry path is `g4[15] → sc15 → c[15] → cout`.

## 7. Stage / block / level equations and instantiation

For `bc<k>_<i>`, let `d = 2^(k-1)`. The upper pair `Gi, Pi` comes from bit `i`, and the lower pair `GiPrev, PiPrev` comes from bit `i-d`, using the most recent available level from §5. Writing `gk[i]` and `pk[i]` for the node’s output wires, the equations are:

```
gk[i] = Gi | (Pi & GiPrev)
pk[i] = Pi & PiPrev
```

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

=== END ===

Combine directed corner cases and random-looking cases. Cover at least:
- all zeros and all ones
- one-hot and alternating-bit operands
- no carry propagation, and local carry generation
- carry propagation across multiple stages
- full propagation from the least significant bit to the most significant bit
- final carry-out equal to 0 and to 1
- representative random operand pairs
- cases aimed at THIS architecture's specific carry structure (name the structure each one targets)

Do NOT compute expected sums. Patterns are applied in the order given.
Return only JSON:
{"patterns": [{"id": "I01", "a": "0x....", "b": "0x....", "reason": "<behaviour this exercises>"}]}