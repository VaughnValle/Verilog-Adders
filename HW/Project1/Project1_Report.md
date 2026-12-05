# Project 1 Report — Carry Skip (CSkipA) and Kogge–Stone (KSA), 8 → 16 bits

**Course:** Design Project I — GenAI for Chip Design · **Branch:** `project1`

> **Authorship note.** Evidence tables, numbers and commands in this report were compiled by Claude
> from the repository artifacts. Every paragraph marked ✍️ is written by me.
> The source-architecture analyses and specifications (`*/source_architecture_analysis.md`,
> `*/adder16_spec.md`) are my own work; an earlier commit (`0993c90`) contained AI-drafted
> versions, which I replaced with my own (`d999bac`) before any RTL was generated.

---

## 1. Selected architectures, source files and scaling rationale

| | Carry Skip | Kogge–Stone |
|---|---|---|
| Source file | `Carry Skip Adder/CSkipA8.v` | `Kogge-Stone Adder/KSA8.v` |
| Target | `CSkipA16` (`CSkipA/final_adder16.v`) | `KSA16` (`KSA/final_adder16.v`) |
| Interface | `output [15:0] sum, output cout, input [15:0] a, b`; no carry-in port | same |
| Scaling | 2 → 4 blocks of 4 bits; 4 `RCA4`, 4 `SkipLogic`, 16 `FA` | 3 → 4 prefix levels (d = 1, 2, 4, 8); 49 `BigCircle`, 16 each `Square`/`SmallCircle`/`Triangle` |

✍️ I chose carry skip because I could start with a 4-bit adder I already understood and trace exactly where a carry gets to take a shortcut. Going from two blocks to four gives the carry two whole middle blocks to skip on its way from bit 0 to the top sum bit.

✍️ I chose Kogge–Stone because it computes the same sum in a different way. Doubling the width adds one prefix level with a reach of eight bits. I can check whether that level is wired correctly by tracing which two groups each node combines.

## 2. Final 16-bit specifications

The full specifications are `CSkipA/spec_versions/adder16_spec_v1.md` and
`KSA/spec_versions/adder16_spec_v1.md` (attach both as appendices). Both were committed in
`d999bac`, before RTL generation (`62272eb`). No revisions were needed for the accepted designs.

✍️ I used bitwise `assign` statements in the leaf cells because Covered reports 0/0 for line and combinational coverage on gate primitives. For carry skip, I kept `skip0` so all four blocks use the same wiring. I named the local RCA outputs `ripple_cout` and the carries selected by the skip logic `block_carry` so I could tell which one feeds the next block. For KSA, each level’s vectors contain only the bits that actually get nodes. If a lower bit has no node at the previous level, I use its most recent pair. For example, `bc4_9` needs the level-1 result for bits [1:0].

## 3. Hierarchy and carry flow

![Carry skip](../../docs/diagrams/png/carry-skip.png)
![Kogge–Stone](../../docs/diagrams/png/kogge-stone.png)

*(8-bit diagrams from the repository.)*

✍️ In CSkipA16, each block has four full adders inside an `RCA4` and one `SkipLogic` that chooses the outgoing carry. A carry generated at bit 0 can ripple through the first block, skip both middle blocks, then ripple through bits 12–14 to reach `sum[15]`. In KSA16, the 16 Squares compute the starting generate and propagate bits. The 49 BigCircles combine them across four levels. At bit 15, the last node joins [15:8] with [7:0] to get the final carry. The SmallCircles drive the carry wires, and each Triangle uses the carry into its bit to compute the sum.

## 4. RTL-generation trajectories

LLM: `@vertexai/anthropic.claude-sonnet-5-5` via the NYU Portkey gateway, max_tokens 8000,
temperature unset (the model rejects it), seed 1234. Loop: generate → `iverilog -g2012 -Wall` →
fixed smoke test (13 vectors) → audit (forbidden constructs + spec conformance) → focused repair,
max 5 iterations.

| Trajectory | Iter 0 | Iter 1 | Files |
|---|---|---|---|
| CSkipA, full spec v1 | compile ✓, smoke ✓, audit ✓ → **accepted** | — | `CSkipA/rtl_iterations/`, `CSkipA/logs/rtl_trajectory.json` |
| KSA, full spec v1 | compile ✓, smoke ✓, audit ✓ → **accepted** | — | `KSA/rtl_iterations/`, `KSA/logs/rtl_trajectory.json` |
| CSkipA, prose-only spec | compile ✓, smoke ✓, **14 conformance deviations** | repaired (32 changed lines) → pass | `CSkipA/experiments/prose_only/` |
| KSA, prose-only spec | compile ✓, smoke ✓, **109 conformance deviations** | repaired (216 changed lines) → pass | `KSA/experiments/prose_only/` |

**Prose-only experiment.** `scripts/make_prose_spec.py` removed all code blocks and tables from
spec v1 and kept every remaining sentence unchanged. The LLM preserved the wiring (all 49 KSA
nodes, all CSkipA block carries) but invented names/internals: KSA cell ports renamed
(`Square(a,b,g,p)`, `Go/Po`, `Co`, `Sum`) and `BigCircle.e` merged away; CSkipA FA wires renamed
(`w_xor/w_and/w_cprop`), `nP` dropped, `c[3:1]` → `c1..c3`. The smoke test passed all of these;
only the conformance audit (`scripts/structure_check.py`) detected them. Limitation: the
conformance diagnostics name the expected identifiers, so the repair was easy.

✍️ I’d classify the prose-only result mainly as a spec error. I asked the model to keep the source port names, but once the tables and code were removed, the prompt didn’t actually give it those names. A port like `Go` could carry the correct value and still fail my audit because I expected `G`. The full specs gave the model the names, equations and connections together, and both generated designs passed the audit on the first try.

## 5. Architecture audit of the final RTL

| Check | CSkipA16 | KSA16 |
|---|---|---|
| Hierarchy / submodules | `FA`, `RCA4`, `SkipLogic`, top ✓ | `Square`, `BigCircle`, `SmallCircle`, `Triangle`, top ✓ |
| Instance counts | 4 `RCA4`, 4 `SkipLogic`, 16 `FA` ✓ | 16 / 49 / 16 / 16 ✓ |
| Carry / prefix structure vs spec | every slice, carry index and `cout` source ✓ | all 49 nodes vs §5 rule ✓ |
| No behavioural shortcut (`+`, `always`, …) | ✓ | ✓ |
| No latches / clocks / state | ✓ | ✓ |
| All outputs driven | ✓ (compile `-Wall`, smoke, 1000 random) | ✓ |
| Tool evidence | `CSkipA/logs/structure_check.log`, `architecture_audit_auto.md` | `KSA/logs/structure_check.log`, `architecture_audit_auto.md` |

The structure checker was itself tested on three planted KSA mistakes (wrong lower group at
`bc4_9` and `bc4_15`, sum-index slip) and caught all three. Valid alternative noted: the LLM
declared KSA cell ports inputs-first; the spec did not fix port order and connections are by name.

✍️ Increasing the width gave CSkipA two more copies of the same 4-bit block. KSA needed more nodes at the first three levels plus eight new distance-8 nodes. I checked the selected carry at each CSkipA block boundary and the upper and lower inputs of all 49 KSA nodes. Both designs kept the requested carry structure, including the final skip mux and prefix level. The audit found no arithmetic shortcut.

## 6. Initial pattern generation

The LLM received each spec and the PDF's list of required cases, with no coverage data, and returned
patterns with a reason for each (`*/test_patterns_initial.json`; prompt in `*/prompts/patterns_initial_prompt.md`).
CSkipA: 23 patterns; KSA: 22. Both include all-zeros/all-ones, one-hot, alternating, local and
full carry propagation (`FFFF+0001`), `cout` = 0 and 1, random pairs and architecture-targeted
cases. Two stated reasons were wrong (CSkipA I15 claimed block 3 had P=1; KSA I15 claimed the carry
into bit 8 goes through `bc4_8`), so the reasons were treated as claims and checked against coverage.

## 7. Coverage by iteration

**CSkipA** (instance-level Covered + near-skip functional coverage, `CSkipA/coverage/coverage_history.md`)

| Iter | Patterns | Line | Toggle 0→1 | Toggle 1→0 | Comb | Mux cross | Near-skip |
|---|---|---|---|---|---|---|---|
| 0 | 23 | 100% (118/118) | 98.2% (324/330) | 98.2% (324/330) | 98.5% (396/402) | 100% (21/21) | **31.2% (5/16)** |
| 1 | 26 | 100% | 98.2% | 98.2% | 98.5% | 100% | 87.5% (14/16) |
| 2 | 30 | 100% | 98.2% | 98.2% | 98.5% | 100% | **100% (16/16)** |

**KSA** (instance-level Covered, `KSA/coverage/coverage_history.md`)

| Iter | Patterns | Line | Toggle 0→1 | Toggle 1→0 | Comb | Uncovered signals / exprs |
|---|---|---|---|---|---|---|
| 0 | 22 | 100% (213/213) | 96.9% (662/683) | 96.5% (659/683) | 93.9% (611/651) | 24 / 39 |
| 1 | 30 | 100% | 99.7% (681/683) | 99.6% (680/683) | 99.7% (649/651) | 3 / 1 |
| 2 | 31 | 100% | 99.7% (681/683) | 99.7% (681/683) | 99.7% (649/651) | 2 / 1 |

**Stopping condition:** after iteration 2 only constant-tied targets remain — CSkipA:
`block_carry[0]`, `rca0.cin`, `rca0.fa0.cin`, `rca0.fa0.w1`, `skip0.cin`, `skip0.P1Cout`;
KSA: `cin`, `tr0.CiPrev` and `tr0`'s `Si` combinations needing `CiPrev=1`. These are exactly
the nets predicted in each spec's §10.

**Near-skip model** (`scripts/funccov.py`): one bin per (block, non-propagating bit) with block
carry-in ≠ ripple carry-out. Validated over 3.2 M (pattern, bug) cases: a dropped block-propagate
term changes the output **iff** its bin is hit. Added because Covered was saturated at iteration 0.

✍️ The biggest gap in CSkipA was easy to miss because all 21 mux bins were already covered. Only 5 of 16 near-skip bins had been hit. Each one needs exactly one bit to block propagation while the incoming and ripple carries differ. `C1_01` hit four such cases at once, one per block. The first round took coverage to 14/16 and the second closed the last two, while Covered’s scores stayed flat because its remaining targets required a tied-low carry to go high. In KSA, the biggest gain came from targeting the `e` wires directly. The eight first-round patterns raised combinational coverage from 611/651 to 649/651.

## 8. Uncovered targets → new tests (examples)

| Design | Uncovered target | New pattern | Why it hits |
|---|---|---|---|
| KSA | `bc1_<even>.e` never 1 (carry never passes through) | `C1_01` `0xFFFF + 0xAAAA` | every odd bit generates into an even bit that propagates |
| KSA | `bc3_8..bc3_11.e` never 1 | `C1_05..C1_08`, e.g. `0x01F0 + 0x0010` | a generate below a fully propagating 4-bit span |
| KSA | `bc3_11.e` rose but never fell (order effect) | `C2_01` `0x0000 + 0x0000` | appended after `C1_08` to drop `e` back to 0 |
| CSkipA | near-skip block 0 bit 1, block 1 bit 5, block 2 bit 9, block 3 bit 12 | `C1_01` `0xAB57 + 0x468A` | one pattern hits all four bins |
| CSkipA | near-skip block 2 bit 11, block 3 bit 14 | `C2_01..C2_04` | `C1_03` had claimed these but missed — re-measurement caught the false claim |

✍️ The explanation for CSkipA’s `C1_03` claimed it hit bit 11 in block 2 and bit 14 in block 3. Both bins were still empty when I checked the coverage report, so they stayed on the list for round 2. KSA’s `bc3_11.e` showed why order matters too. The last pattern in round 1 drove it high. Appending `0000 + 0000` made it fall, which was the transition I still needed to see.

## 9. Golden model and final self-checking simulation

`golden_model.py` (`sum = (a+b) & 0xFFFF`, `cout = (a+b) >> 16`), shared by both designs (identical
interfaces, no carry-in). Validated by `test_golden_model.py`: 8 hand-computed vectors, exhaustive
8-bit cross-check (131,072 cases) and 200,000 random 16-bit pairs against an independent bit-serial
model, plus range checks.

| | Final self-checking TB (optimized patterns) |
|---|---|
| CSkipA16 | **PASS 30/30** (`CSkipA/logs/final_sim.log`) |
| KSA16 | **PASS 31/31** (`KSA/logs/final_sim.log`) |

No RTL bug was exposed by the stronger testbench, so no return to the repair loop was needed.

## 10. Random stress (1,000 pairs, seed 2026)

| | Result |
|---|---|
| CSkipA16 | **PASS 1000/1000** (`CSkipA/logs/stress_sim.log`) |
| KSA16 | **PASS 1000/1000** (`KSA/logs/stress_sim.log`) |

## 11. Bug-detection comparison (initial vs optimized patterns)

| | Bug (one line, `bug_experiment/buggy_adder16.v`) | Initial | Optimized | Exposing vector |
|---|---|---|---|---|
| CSkipA | `SkipLogic`: `P = p0 & p2 & p3` (p1 dropped) | **missed** 0/23 | **detected** 2/30 | `C1_01 0xAB57+0x468A`: sum `0xE1D1` vs `0xF1E1`; `C1_02`: only `cout` wrong |
| KSA | `bc3_9` lower pair `g2[4]/p2[4]` instead of `g2[5]/p2[5]` | **missed** 0/22 | **detected** 1/31 | `C1_06 0x03E0+0x0020`: sum `0x0000` vs `0x0400` |

Both correct DUTs pass again after restore (`bug_experiment/restore_sim.log`).

✍️ For CSkipA’s `AB57 + 468A`, the low nibble is `7 + A`. Its propagate pattern is `1101`, so bit 1 is the only thing stopping block 0 from skipping. The block generates a carry of 1, but dropping `p1` makes the mux forward its incoming 0. The faulty sum is `E1D1` instead of `F1E1`. The other exposing vector, `C1_02`, changes only `cout`, so a sum-only check would miss it. For KSA, `03E0 + 0020` generates at bit 5 and propagates through bits 6–9. That makes `bc3_9.e` go high, the exact coverage target behind `C1_06`. The wrong lower group ends at bit 4 and misses the generate, so bit 10 stays low and the sum is `0000` instead of `0400`.

## 12. Comparing the two architectures

✍️ CSkipA was easier to scale by inspection because the same block repeats four times. In KSA, adding a prefix level meant checking a different lower input at each bit. Both full specs produced first-try passes. With prose alone, the wiring still worked, but names and internal signals drifted. Covered helped me find specific KSA nodes to exercise. For CSkipA I needed a separate check for the case where just one propagate bit prevents a skip. Both initial suites had 100% line coverage and still missed their planted bugs, so that score alone couldn’t tell me whether the tests would catch a wrong carry.

## 13. Limitations and lessons learned

Known limitations (factual):
- Covered (git master, reports `covered-20090802`) cannot parse Icarus 13's `$comment` VCD lines; the flow
  strips them with `grep -v '^\$comment'` before scoring.
- Temperature cannot be set for this model, so generation is not exactly reproducible; every raw
  response is saved instead.
- Simulation is zero-delay: the speed benefit of the skip path and the prefix tree is not measured.
- The near-skip model is stimulus-level functional coverage computed in Python, not inside Covered.
- The conformance checker encodes spec v1, so its repair diagnostics reveal the expected names.

✍️ What I’d carry into the next project:

- I’d put one boundary connection in the spec by name. Seeing `bc4_9` take its lower input from level 1 makes the “most recent level” rule much easier to apply.
- I’d check the generated pattern’s explanation against the measured bin before counting the target as covered. For a missing falling edge, I’d also check which pattern ran immediately before it.
- I’d plant a one-line wiring error early and see whether the testbench catches it. That tells me something a passing run on the correct adder can’t.
- I’d keep timing claims separate from the simulation results. I can trace where a carry skips a block, but these zero-delay runs don’t measure how much time that saves.

## 14. Reproduction

Tools: Icarus Verilog 13.0, Covered `covered-20090802` (built from github.com/chiphackers/covered),
Python 3.14.9, Linux. LLM settings in `llm_config.json`; API key via `PORTKEY_API_KEY` or the
git-ignored `HW/portkey_api.txt`; NYU VPN required for LLM steps.

```bash
python3 test_golden_model.py
python3 scripts/flow.py rtl A                       # A = CSkipA or KSA
python3 scripts/structure_check.py A
python3 scripts/flow.py patterns A
python3 scripts/flow.py cov A --iter 0
python3 scripts/flow.py refine A --iter 1           # then --iter 2
python3 scripts/coverage_table.py A
python3 scripts/flow.py golden A
python3 scripts/flow.py stress A --n 1000 --seed 2026
python3 scripts/flow.py bug A --buggy bug_experiment/buggy_adder16.v
# prose-only experiment
python3 scripts/make_prose_spec.py A
python3 scripts/flow.py rtl A --spec experiments/prose_only/adder16_spec_prose_only.md --tag prose_only
```

Exact `iverilog`/`vvp`/`covered` command lines are recorded in each `*/logs/*.log`. Commits:
`d999bac` specs · `62272eb` Phase III · `2a808c9` Phases IV–V · `6898b3a` Phases VI–VII.
