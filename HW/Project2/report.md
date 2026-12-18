# Project 2 — Yosys-guided optimization of two 16-bit adders

**CSkipA D4 reduced area by 1.86% and delay by 16.13%.** It was the smallest and fastest carry-skip result.
For the KSA baseline, D3 had the lowest area and D4 the lowest delay. Both changed the prefix topology.
Among designs that retained the dense four-level Kogge–Stone graph, **D0 reduced delay by 16.78%** at a
5.33% area cost. None of those dense variants reduced area.

**Project owner** · VaughnValle

The experiment used an LLM to propose RTL changes. AI assistance also supported the report
analysis, the Pareto plot correction and the 20 candidate explanations. Section 4 describes
the proposal workflow, and section 12 shows how to reproduce the measurements.

## 1. Starting architectures and Project 1 status

CSkipA16 starts with four 4-bit ripple blocks, each followed by a skip unit. KSA16 starts with 49 binary
prefix nodes at distances 1, 2, 4 and 8. Both copies in `<arch>/baseline/adder16_baseline.v` match
the Project 1 RTL at the commit referenced by `p2-baselines`. The tag was added after the experiment.

The refined Project 1 tests passed 30/30 for CSkipA and 31/31 for KSA. They exposed two mismatches and
one mismatch, respectively, in the intentionally faulty designs. Neither initial suite caught its bug.
Each restored design also passed 1,000 random vectors. Project 2 added the 13 smoke cases to those
refined and random sets, giving 1,043 and 1,044 checks per run. Both baselines compiled without warnings
and passed regression, self-equivalence and the structural check. The original results are under
`<arch>/baseline/project1_evidence/`.

## 2. Fixed experiment contract

- Both tops take unsigned `a[15:0]` and `b[15:0]` and output the combinational 17-bit result
  `{cout, sum}`. There is no external carry-in, clock or state.
- Series S1 used Yosys 0.66 (`86f2ddebc-dirty`), Icarus 13.0 (`v13_0-dirty`) and Python 3.14.9.
  The replay machine reports ABC 1.01 (built June 19, 2026). [Environment](environment.md)
  records the OS, full build strings, library origin and SHA-256.
- Every scored design used Nangate45 `NangateOpenCellLibrary_typical.lib`, driver `BUF_X1`, a 10 fF
  load and `-D 220` ps. Half the faster baseline’s natural delay rounded to the nearest 10 ps set that
  target. Both baselines missed it, and each mapped identically with and without it.
- `stat -liberty -json` supplies mapped cell area, count and mix. ABC `stime -p` supplies delay.
  The synthesis template loads cell pin directions with `read_liberty -lib` before mapping so Yosys can
  check the mapped drivers. Section 9 describes the equivalence template change.
- The area track minimizes area with delay ≤ 1.10 times baseline. The delay track minimizes delay
  with area ≤ 1.25 times baseline. Each ratio uses that architecture’s own baseline.

## 3. Baselines

| Architecture | Top | A₀ (µm²) | D₀ (ps) | Cells | Cell mix |
|---|---|---|---|---|---|
| CSkipA | `CSkipA16` | 128.478 | 444.88 | 77 | AND2_X1×7, AOI21_X4×7, NAND2_X1×9, NOR2_X1×7, NOR2_X2×1, OAI21_X2×2, OAI21_X4×6, OR2_X1×6, OR2_X2×1, XNOR2_X1×21, XNOR2_X2×1, XOR2_X1×9 |
| KSA | `KSA16` | 119.7 | 526.73 | 95 | AND2_X1×7, AOI211_X1×2, AOI21_X1×7, AOI221_X2×2, AOI22_X1×2, INV_X1×1, NAND2_X1×13, NOR2_X1×14, NOR3_X1×1, NOR3_X2×1, OAI211_X1×4, OAI21_X1×4, OAI221_X2×1, OAI22_X1×1, OAI22_X2×1, OR2_X1×5, OR3_X1×1, OR3_X2×1, XNOR2_X1×12, XNOR2_X2×1, XOR2_X1×14 |

Both independent runs per architecture agreed on all four measurements. Formal checks also proved
each mapped netlist equivalent to its RTL.

### Why the four-level KSA took longer

KSA took **81.85 ps longer** despite having fewer cells on its critical path. Its path from `b[2]`
to `cout` crosses ten cells. The XOR and AOI221 at the start already put arrival time at 157.7 ps.
A NOR3 later drives four loads. The second AOI221 brings arrival time to 406.6 ps with three cells left.
A prefix operation can require several physical gates, and those gates differ in drive strength and load.

CSkipA’s path from `b[1]` to `sum[15]` crosses 16 cells. By the fourth cell it has reached only 125.3 ps.
Most of the middle stages are strong AOI21/OAI21 gates driving two loads each. The ordinary skip mux
selects `cin` only when the ripple output already equals `cin`. That redundancy allows the mapper to
collapse the bypass. The resulting path looks like a ripple, yet its individual stages are cheap enough
to finish sooner. Both traces appear under `<arch>/baseline/synth_run1/synth/yosys.log` in the
`ABC: Path` lines.

## 4. Optimization algorithm

The run records identify Claude Code (`claude-opus-5-5`) as the proposal source. Each prompt gave
the fixed interface, rules, objective and limit, baseline and best measurements, parent RTL, mapped
cell mix, critical path and prior outcomes. Each response proposed one change. Sampling controls were
unavailable. The loop saved the prompt, model input, raw response and extracted RTL for each attempt.

The first parent was the baseline. Later prompts used the best feasible proposal in that track, even
if it had yet to beat the baseline. A compile failure allowed up to two focused repairs. A regression or
port-equivalence failure ended that proposal. After the structural check, Yosys mapped the design and
the parser checked the reports. A further proof compared each mapped netlist with its RTL. The budget
was five proposals per track, giving ten synthesized designs per architecture against a minimum of six.

In the plots and discussion, **A0–A4** and **D0–D4** denote area and delay iterations. Parent IDs
refer to the same track. The final classification compares both tracks and the baseline. A candidate
dominates another only when it is at least as good on both metrics and strictly better on one.
The tables mark a missed track limit first. **Accepted** denotes a feasible point on the measured
frontier. Architectural eligibility is evaluated separately. Each `result.json` retains the original
decision at evaluation time.

## 5. Results — CSkipA16

All ten designs passed the fixed regression and port-level proof. One reached the final frontier,
eight were dominated and one exceeded the area track’s delay limit.

| Track | Iter | Parent | Final class | Area (µm²) | Delay (ps) | Cells | A/A₀ | D/D₀ | Measured structure |
|---|---|---|---|---|---|---|---|---|---|
| baseline |  |  | baseline | 128.478 | 444.88 | 77 | 1.0 | 1.0 | 4 skip units [3:0] [7:4] [11:8] [15:12] |
| area | 0 | baseline | dominated | 126.882 | 449.38 | 77 | 0.9876 | 1.0101 | 3 skip units [7:4] [11:8] [15:12] |
| area | 1 | iter_00 | dominated | 126.882 | 449.38 | 77 | 0.9876 | 1.0101 | 3 skip units [7:4] [11:8] [15:12] |
| area | 2 | iter_00 | dominated | 126.882 | 449.38 | 77 | 0.9876 | 1.0101 | 2 skip units [11:8] [15:12] |
| area | 3 | iter_00 | constraint-violating | 129.542 | 496.92 | 79 | 1.0083 | 1.117 | 3 skip units [7:4] [11:8] [15:12] |
| area | 4 | iter_00 | dominated | 131.936 | 464.94 | 80 | 1.0269 | 1.0451 | 3 skip units [7:4] [11:8] [15:12] |
| delay | 0 | baseline | dominated | 129.276 | 394.16 | 89 | 1.0062 | 0.886 | 4 skip units [3:0] [7:4] [11:8] [15:12] |
| delay | 1 | iter_00 | dominated | 132.734 | 448.04 | 85 | 1.0331 | 1.0071 | 5 skip units [1:0] [4:2] [8:5] [12:9] [15:13] |
| delay | 2 | iter_00 | dominated | 132.734 | 448.04 | 85 | 1.0331 | 1.0071 | 5 skip units [1:0] [4:2] [8:5] [12:9] [15:13] |
| delay | 3 | iter_00 | dominated | 141.246 | 377.84 | 84 | 1.0994 | 0.8493 | 3 skip units [7:4] [11:8] [15:12] |
| delay | 4 | iter_03 | accepted | 126.084 | 373.14 | 88 | 0.9814 | 0.8387 | 4 skip units [4:2] [8:5] [12:9] [15:13] |

![CSkipA normalized area and delay. D4 is the sole frontier point.](CSkipA/pareto.png)

### What changed in the mapped circuit

**D4 won both metrics** at 126.084 µm² and 373.14 ps. Relative to baseline it saved 2.394 µm² and
71.74 ps even though cell count rose from 77 to 88. Separating block generation from the sum ripple
let the mapper use smaller gates for much of the carry logic. The combined number of `AOI21_X4`
and `OAI21_X4` cells fell from 13 to 3. The new path includes a `NOR4_X4` and an `OAI211_X2`
and reaches the high sum in 11 stages. Peak internal fanout rose from two to four loads.
The shorter path outweighed the extra load at individual nodes.

**Within the area track**, A0, A1 and A2 tied at 126.882 µm² and 449.38 ps. Dropping the first
skip unit saved 1.24% area at a 1.01% delay cost. The only cell-mix difference from baseline was
one `OAI21_X4` replaced by an `OAI21_X2`. Simplifying the other skip equations in A1 and merging
the low eight bits in A2 left the same mapped counts, timing and path sequence. A3 missed the
489.37 ps limit. A4 restored feasibility but lost to the baseline on both metrics.

**Search behavior.** Area stopped improving after A0. The delay search revisited the same 2-3-4-4-3
split in D1 and D2. Both RTL files contain independent generate chains, despite the claim in D2’s
response that D1 omitted them. Parameterizing the modules left both at 85 cells and 448.04 ps.
Removing the first skip in D3 and then revisiting the variable split in D4 produced the only
non-dominated result. Short end blocks helped once the carry path could bypass intermediate work.

## 6. Results — KSA16

All ten passed regression, port-level equivalence and their numerical constraints. Four candidates
share three distinct frontier points. Six are dominated.

| Track | Iter | Parent | Final class | Area (µm²) | Delay (ps) | Cells | A/A₀ | D/D₀ | Measured structure |
|---|---|---|---|---|---|---|---|---|---|
| baseline |  |  | baseline | 119.7 | 526.73 | 95 | 1.0 | 1.0 | 49 prefix cells, depth 4 |
| area | 0 | baseline | dominated | 121.828 | 504.13 | 76 | 1.0178 | 0.9571 | 32 prefix cells, depth 5 |
| area | 1 | iter_00 | accepted | 123.69 | 463.52 | 77 | 1.0333 | 0.88 | 27 prefix cells, depth 5 |
| area | 2 | iter_00 | dominated | 120.232 | 492.84 | 77 | 1.0044 | 0.9357 | 27 prefix cells, depth 6 |
| area | 3 | iter_02 | accepted | 123.69 | 463.52 | 77 | 1.0333 | 0.88 | 26 prefix cells, depth 6 |
| area | 4 | iter_02 | dominated | 119.434 | 477.49 | 76 | 0.9978 | 0.9065 | 24 prefix cells, depth 7 |
| delay | 0 | baseline | dominated | 126.084 | 438.36 | 94 | 1.0533 | 0.8322 | 49 prefix cells, depth 4 |
| delay | 1 | iter_00 | dominated | 129.276 | 466.25 | 91 | 1.08 | 0.8852 | 49 prefix cells, depth 4 |
| delay | 2 | iter_00 | dominated | 126.882 | 440.49 | 94 | 1.06 | 0.8363 | 49 prefix cells, depth 4 |
| delay | 3 | iter_00 | accepted | 119.168 | 474.45 | 86 | 0.9956 | 0.9007 | 41 prefix cells, depth 3 |
| delay | 4 | iter_00 | accepted | 125.552 | 425.04 | 89 | 1.0489 | 0.8069 | 35 prefix cells, depth 3 |

![KSA normalized area and delay. D3, A1 and A3 together, and D4 form the frontier.](KSA/pareto.png)

### Area, delay and convergence

**D3 had the smallest area** at 119.168 µm², down 0.532 µm² (0.44%). It retained two binary levels
and replaced the upper two with one layer of generate-only cells combining up to four groups.
Completed carries need no outgoing group propagate. The mapped design fell from 95 to 86 cells,
including five fewer `NAND2_X1` cells. Larger gates such as `AOI222_X2` and `OAI211_X4` offset
much of the savings. Its 474.45 ps delay also improved on baseline.

**D4 was fastest** at 425.04 ps, a 101.69 ps (19.31%) reduction for 5.852 µm² (4.89%) more area.
Its critical path moved to `b[0]` through 12 gates to `sum[14]`. Peak internal fanout stayed at four.
Moving the wider merge to the inputs changed which gates carried late signals. D3 and D4 each have
three RTL levels and 12 mapped critical-path cells, yet D4 finished 49.41 ps sooner.

**The sparse search repeatedly traded depth for nodes.** A0 through A4 reduced the node count
from 32 to 24 while depth grew from five to seven. Area oscillated. A1 shared the low-byte carry
through a Sklansky subtree, and A3 removed a different intermediate group from A2. Their
`synth/mapped.v` files are byte-identical. The search recorded A3 as a duplicate under its
“dominated” label. The final analysis keeps both at (1.0333, 0.8800) since neither is strictly better.
A4 saved 0.22% area within the area track, but D3 was both smaller and faster. From D3 through
A1/A3 to D4, spending more area bought lower delay. The delay search returned to D0 as parent
after each slower trial and improved again only on the final proposal.

### Architecture decision

**None of A0–A4 preserves the Project 1 Kogge–Stone topology.** The
[original specification](KSA/baseline/project1_evidence/adder16_spec_v1.md) requires 15, 14, 12
and 8 nodes at offsets 1, 2, 4 and 8. For example, the baseline forms a pair ending at bit 2
in the first level. A0 pairs odd positions and fills the even carry later. A1 uses a Sklansky
subtree, A2 nests the sparse reduction, and A3 and A4 use Brent–Kung-like sharing or reconstruction.
These are **cross-architecture parallel-prefix experiments**. The prompts allowed such changes.
The guard counts module instances, including `SmallCircle` taps, so passing it cannot certify the graph.

D0 and D2 keep the dense wiring with a different carry encoding. D1 keeps the node positions
but computes Ling pseudo-carries. D3 and D4 are mixed-radix variants outside the four-level graph.
Under a topology-preserving rule, **D0 is the fastest** at 438.36 ps and 126.084 µm²
(0.8322× delay, 1.0533× area). No such design beats baseline area. Retaining every
Project 1 cell equation would also exclude the encoding changes. The supplied Project 2
contract makes topology preservation conditional, so the tables retain all functionally verified
experiments and identify those departures explicitly.

## 7. Best designs

| Architecture | Track | Iter | Area (µm²) | Delay (ps) | A/A₀ | D/D₀ | RTL |
|---|---|---|---|---|---|---|---|
| CSkipA | area | 0 | 126.882 | 449.38 | 0.9876 | 1.0101 | `CSkipA/best_area.v` |
| CSkipA | delay | 4 | 126.084 | 373.14 | 0.9814 | 0.8387 | `CSkipA/best_delay.v` |
| KSA | area | 4 | 119.434 | 477.49 | 0.9978 | 0.9065 | `KSA/best_area.v` |
| KSA | delay | 4 | 125.552 | 425.04 | 1.0489 | 0.8069 | `KSA/best_delay.v` |

The files above are the **winners within each search track**. Across both tracks, the area choices
would be CSkipA D4 and [KSA D3](KSA/delay_track/iter_03/candidate.v). For the original dense
KSA graph, keep the baseline for area and use [D0](KSA/delay_track/iter_00/candidate.v) for delay.

### CSkipA A0 and D4

**A0** keeps four 4-bit ripple blocks. The first has a fixed zero carry-in. When every low bit
propagates, the first ripple carry is zero. Otherwise the skip unit would select that same ripple
output. The direct connection to block 1 is therefore exact. Three skip units remain. A0 is the
earliest of three equal area-track results.

**D4** starts with a two-bit ripple. The following blocks span bits 4–2, 8–5, 12–9 and 15–13.
Each computes sums with the actual incoming carry and computes a second carry `G` with
`RCAGen` starting at zero. If the block propagates throughout, it passes the incoming carry.
Otherwise a generate or kill inside the block determines the output independently of that input,
so the skip unit can select `G`. Both winners retain carry-skip behavior. Neither reproduces
the [Project 1 requirement](CSkipA/baseline/project1_evidence/adder16_spec_v1.md) for four identical
blocks with a skip after every block.

### KSA A4 and D4

**A4** reuses the completed carry `gf[14]` that already feeds the highest sum bit. One gray cell
forms `cout = g[15] | (p[15] & gf[14])`. Removing the four-node column for bit 15 saves three nodes
relative to A2. The deepest prefix now has seven levels. ABC still reports the critical endpoint
at `sum[15]`. This is the smallest sparse area-track design.

**D4** computes `g = a & b` and `t = a | b`. Its first level combines up to four adjacent bits.
The next levels merge groups four and eight positions apart. For instance, the final node for bit 15
combines the upper and lower bytes to drive `cout`. The sum XORs still use `a ^ b` and the preceding
carry. This arrangement takes 15 + 12 + 8 = 35 prefix nodes.

## 8. Successful and unsuccessful proposals

The comparisons below use each proposal’s actual parent. All four passed the arithmetic checks.
The unsuccessful proposals missed their optimization goals.

| Proposal | Parent | Area change (µm²) | Delay change (ps) | Outcome |
|---|---|---:|---:|---|
| CSkipA D4 | D3 | −15.162 | −4.70 | Improved both metrics |
| KSA D0 | Baseline | +6.384 | −88.37 | Faster with the same prefix graph |
| CSkipA A3 | A0 | +2.660 | +47.54 | Over the delay limit |
| KSA D1 | D0 | +3.192 | +27.89 | Dominated by its parent |

**CSkipA D4.** D3 had already separated the block generates and removed the first skip.
The next hypothesis was that short end blocks could reduce the wait for the first carry and
the final sum. The longest path moved from `sum[11]` to `sum[15]` and shrank from 13 to 11 gates.
The combined count of X4 AOI21/OAI21 gates fell from 12 to 3. That explains how adding four cells
could still save area. D1 and D2 show why the split alone was insufficient.

**KSA D0.** Replacing XOR propagation with OR transmission aimed to remove the early XOR delay.
The only differing input pair is `11`, which generates a carry regardless of the incoming value.
ABC’s new path starts with `OAI211_X2` and `AND3_X2` and reaches 93.7 ps at stage two, compared
with 157.7 ps in the baseline. The new path ends at `sum[15]` after 11 cells. Four `CLKBUF_X2`
cells and a different gate mix came with the improvement, but area stayed below 149.625 µm².

**CSkipA A3.** Sharing `p = a ^ b` between the sum and a carry selector was intended to eliminate
the separate generate term. For equal bits the carry equals `a`, otherwise it equals `cin`.
The mapped path still has 16 cells, now ending at `cout`. It starts with OAI211, AND3 and NOR3,
reaching 138.5 ps after three gates versus A0’s 92.5 ps. The extra logic raised count from 77
to 79 and pushed delay 7.55 ps over the limit. Limiting the rewrite to the upper half in A4
recovered timing margin but increased area further.

**KSA D1.** Ling pseudo-carries let the first level OR adjacent generates. The shifted transmit
terms and final `c[i] = t[i] & H[i]` still have to deliver true carries to the sum XORs. The new
12-cell path ends with OR2, AOI22 and XNOR2, compared with D0’s 11-cell path. The netlist has six
`BUF_X1` cells and three fewer cells overall than D0. The simpler first level did not reduce
end-to-end delay or area.

## 9. Equivalence checks and warnings

All 20 candidates compiled without serious warnings, passed the full regression and proved all
17 output bits against their baselines. Every port-level `equiv_status -assert` returned zero with
zero unproven cells. Every mapped netlist also passed a separate proof against its candidate RTL.

The unmodified assignment template left unproven cells in **10 cases** (CSkipA A2 and D0–D4,
KSA D0–D3). It pairs internal wires by name even when a new block boundary or carry encoding
changes their meaning. For example, CSkipA D0’s skip logic now receives a block generate
computed with carry-in fixed at zero, so an internal mux term can differ while the selected carry remains correct. In D4,
the original check left 62 cells unproven, including nine output bits. The port-level script
hides internal names on both sides before `equiv_make` and proves the full external contract.
[Environment](environment.md) lists the original failures. Both logs remain in each attempt.

ABC consistently reported two multi-output library cells and a combinational network.
These messages describe the library and the intended circuit. The mapped driver checks and
netlist proofs passed. The archived prompts include timing and cell mix but omit these recurring
warnings. The logs preserve them.

## 10. Comparing the architectures

Both searches tried to start carry computation earlier. CSkipA could calculate a block generate
while waiting for the preceding block. The shift from baseline to D0 cut three mapped stages and
50.72 ps. KSA already computed groups in parallel. Its main opportunity was the cost of the first
carry computation. D0 kept every prefix position, added one mapped stage and still saved 88.37 ps.

Removing redundant logic also behaved differently. A direct connection at CSkipA’s fixed-zero
input saved area without reducing cell count. KSA A0 removed 17 prefix nodes and 19 mapped cells,
yet area rose 2.128 µm². The sparse mapping used stronger gates, including X4 drivers absent from the
KSA baseline. The carry-skip search ended with a single point that dominated the baseline and every other
proposal. The prefix search retained a measurable area-delay tradeoff.

### Which design fits each goal?

| Design goal | Choice | Area (µm²) | Delay (ps) | Area vs. baseline | Delay vs. baseline |
|---|---|---:|---:|---:|---:|
| Carry-skip, either objective | CSkipA D4 | 126.084 | 373.14 | −1.86% | −16.13% |
| Minimum prefix area | KSA D3 | 119.168 | 474.45 | −0.44% | −9.93% |
| Minimum prefix delay | KSA D4 | 125.552 | 425.04 | +4.89% | −19.31% |
| Fastest dense four-level graph | KSA D0 | 126.084 | 438.36 | +5.33% | −16.78% |

CSkipA D4 and KSA D0 mapped to exactly the same area. At that area, CSkipA D4 was 65.22 ps
faster. The lowest-area prefix variant, KSA D3, saved 6.916 µm² relative to CSkipA D4 at a
cost of 101.31 ps. These comparisons apply to the measured designs under the S1 constraints.

## 11. Limitations and lessons

The measurements cover unsigned 16-bit addition at one library corner, one driver/load pair and
one ABC target. ABC delay estimates exclude routed interconnect and do not establish signoff timing.
Power was outside the experiment. Five proposals per track cannot establish an optimum. The saved
responses make the measurements reproducible even if a new model run proposes different RTL.

The local library matches the recorded OpenROAD-flow-scripts SHA-256. The instructor’s archive
was unavailable for comparison. If the hashes differ, both baselines and all proposals need a
separate measurement series using the course copy.

### Lessons

- Trace an actual input-to-output path before predicting speed from prefix depth. KSA D3 and D4 show how much the placement of a wide merge matters.
- Inspect drive strengths when area and cell count move in opposite directions. CSkipA D4 added 11 cells while saving area.
- Check generated explanations against the RTL. CSkipA D1 already contained the independent carry chains that the next response claimed to restore.
- Keep functional proof, topology review and Pareto ranking separate. A sparse tree can pass every output check and still change the assigned carry graph.

## 12. Reproduction

Run from the repository root with the tools in section 2, Matplotlib and the local library in
`HW/Project2/lib/`. Keep `HW/Project1/` beside Project 2 for the golden model and test generator.
The following Bash commands replay the stored proposals in timestamp order in a temporary copy.
This preserves the original explanations, timestamps, evidence and evaluation history.

```bash
set -eu
cd HW/Project2
python3 common/explain.py --missing
sha=8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1
echo "$sha  lib/NangateOpenCellLibrary_typical.lib" | sha256sum -c -
work=$(mktemp -d)
cp -a ../Project1 ../Project2 "$work/"
cd "$work/Project2"
for action in freeze verify calibrate measure; do
  python3 common/baseline.py "$action"
done
python3 - <<'PY'
import json, subprocess, sys
from pathlib import Path
runs = [(p, json.loads(p.read_text()))
        for p in Path(".").glob("*/*_track/iter_*/result.json")]
assert len(runs) == 20
for path, old in runs:
    path.rename(path.with_name("archived.json"))
for path, old in sorted(runs, key=lambda item: item[1]["timestamp"]):
    subprocess.run([sys.executable, "common/run_candidate.py", "evaluate",
                    old["architecture"], old["track"], str(old["iteration"])],
                   check=True)
    new = json.loads(path.read_text())
    assert new["gates_passed"] and new["gl_equivalence"] == "pass"
    for key in ("hashes", "regression", "equivalence", "metrics",
                "normalized", "classification"):
        assert new[key] == old[key], (path, key)
PY
python3 common/prefix_depth.py KSA/*_track/iter_*/candidate.v
python3 common/plot_pareto.py
```

For a new proposal, [README](README.md) describes the `step.py` prompt and response sequence.
To check fanout, count the receiving cell input pins per internal wire in each `synth/mapped.v`,
excluding primary inputs and outputs. Use the `ABC: Path` and `Start-point` lines in the neighboring
`yosys.log` to verify path lengths and endpoints. Each candidate’s files are in
`<arch>/<track>_track/iter_NN/attempt_0/`.
