# Experiment environment — Project 2, series S1

Every baseline and candidate in this series uses exactly the configuration below
(`common/config.json`). Changing any of it starts a new series and requires re-running the baselines.

## Tools

| Item | Value |
|---|---|
| Yosys | `Yosys 0.66 (git sha1 86f2ddebc-dirty, g++ 16.1.1 -march=x86-64-v3 -mtune=haswell -O3 -fno-plt -fexceptions -fstack-clash-protection -fcf-protection -mpclmul -ffile-prefix-map=/startdir/src=/usr/src/debug/yosys -fPIC -O3) [startdir/yosys at makepkg]` |
| ABC (replay machine) | `UC Berkeley, ABC 1.01 (compiled Jun 19 2026 19:35:26)` |
| Icarus Verilog | `Icarus Verilog version 13.0 (stable) (v13_0-dirty)` |
| Python | `3.14.9` |
| OS | `Linux-7.3.3-1-cachyos-x86_64-with-glibc2.44` |
| LLM | Claude (`claude-opus-5-5`) run as a Claude Code subagent — see "LLM" below |

## Liberty library

| Item | Value |
|---|---|
| File | `lib/NangateOpenCellLibrary_typical.lib` (excluded from Git) |
| SHA-256 | `8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1` |
| Source | https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/master/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib |
| Units | time `1ns` in the file; ABC reports delay in **ps**; capacitance **fF**; area **um^2** (sum of cell areas) |

The local OpenROAD-flow-scripts copy matches the frozen S1 hash. The course archive
`NangateOpenCellLibrary_typical.zip` was unavailable for comparison. Compare the SHA-256 of its
extracted Liberty file with this value. A different library requires a separate experiment series
with fresh measurements of both baselines and all candidates.

## ABC settings

`common/abc.constr` (identical for every design):
```
set_driving_cell BUF_X1
set_load 10.0
```
Delay target `-D 220` ps. Rule fixed before any candidate was generated: 50% of the faster
baseline's natural delay (calibration run without `-D`), rounded to 10 ps.
Calibration natural delays: {"CSkipA": 444.88, "KSA": 526.73}.
Observation: with `-D 220` both baselines map to exactly the same netlist as without a target
(the target is unreachable, so ABC's `&nf/upsize/dnsize -D` steps change nothing). The setting is still frozen.

## Baselines (Phase I)

| Architecture | Top | A0 (um^2) | D0 (ps) | Cells | Two runs identical | Mapped netlist == RTL |
|---|---|---|---|---|---|---|
| CSkipA | `CSkipA16` | 128.478 | 444.88 | 77 | True | pass |
| KSA | `KSA16` | 119.7 | 526.73 | 95 | True | pass |

## Synthesis script — one documented addition to the PDF template

`common/synth_template.ys` = the PDF Phase II template plus a first line `read_liberty -lib @LIB@`.
Reason: without it, Yosys does not know the pin directions of the mapped Nangate cells, and `check`
reports every output bit as "used but has no driver" (16 `sum` bits + `cout` on the unmodified baseline),
which the PDF requires treating as a synthesis failure. With the line, the same baseline reports no
undriven outputs and identical area/delay (the cells were always connected: the mapped netlist is proven
equivalent to the RTL with the Liberty cell functions, see `common/gl_equiv_template.ys`).
The unmodified PDF template is kept as `common/synth_template_pdf_original.ys`.

## Equivalence script — one documented addition to the PDF template

`common/equiv_template.ys` = the PDF Phase IV template plus `rename -hide w:* x:* %d` before
`equiv_make`, so only the **ports** (the functional contract) are paired. Reason: `equiv_make` also pairs
internal nets that merely share a name. Test (kept in the project notes): a candidate whose outputs are
identical to the baseline but whose internal `skipN.P0Cout` differs fails the PDF template (3 unproven
cells) and passes the port-level script, while a real bug (dropped block-propagate term) fails both.
Both scripts run on every candidate; `result.json` records both results, and acceptance uses the
port-level one (zero unproven `$equiv` cells and exit code 0, as the PDF requires).


Candidates that the PDF's original template rejects (all of them pass every other check):

| Candidate | Unproven cells, PDF template | Port-level proof | Regression | RTL == mapped netlist |
|---|---|---|---|---|
| CSkipA area iter_02 | 85 (9 on output bits) | pass | 1043/1043 | pass |
| CSkipA delay iter_00 | 3 (0 on output bits) | pass | 1043/1043 | pass |
| CSkipA delay iter_01 | 148 (14 on output bits) | pass | 1043/1043 | pass |
| CSkipA delay iter_02 | 63 (11 on output bits) | pass | 1043/1043 | pass |
| CSkipA delay iter_03 | 3 (0 on output bits) | pass | 1043/1043 | pass |
| CSkipA delay iter_04 | 62 (9 on output bits) | pass | 1043/1043 | pass |
| KSA delay iter_00 | 29 (0 on output bits) | pass | 1044/1044 | pass |
| KSA delay iter_01 | 59 (0 on output bits) | pass | 1044/1044 | pass |
| KSA delay iter_02 | 33 (0 on output bits) | pass | 1044/1044 | pass |
| KSA delay iter_03 | 29 (0 on output bits) | pass | 1044/1044 | pass |

The output-bit failures come from `equiv_make` aliasing: it pairs each output bus through the
names of the internal wires that drive it (e.g. baseline `rca0.fa0.sum`, `skip0.p0` vs candidate
`rca4.g_bit[2].fa.sum`). When block sizes change, these name lists no longer line up bit for bit,
so equal outputs are reported as unproven (see `equiv/equiv_pdf_original.log`, 'Presumably
equivalent wires'). The port-level script proves every output from the primary inputs alone.

## Correctness gates (in order; any failure stops the candidate before synthesis)

1. compile: `iverilog -g2012 -Wall` with the frozen `<arch>/baseline/regression_tb.v` (benign
   `timescale` notes only);
2. regression: all 1043+
   vectors per architecture (Project 1 smoke + coverage-refined + 1000 random, seed 2026), zero mismatches,
   no X/Z outputs;
3. formal equivalence vs the frozen baseline (port-level script above);
4. structural screen (`flowlib.arch_guard`) for ports, arithmetic shortcuts, state and delays.
   CSkipA needs full-adder instances and at least two skip units. KSA needs at least 15
   prefix-related instances by name, including carry taps. See report section 6 for the separate
   topology review.
5. synthesis + fail-closed parsing (`common/parse_reports.py`).

## LLM

The course Portkey key expired at the end of the semester; the instructor approved using the student's
own LLM. Each prompt (`attempt_N/prompt.md`) is wrapped in `attempt_N/llm_input.md` and given to a fresh
Claude Code subagent (model `claude-opus-5-5`, no sampling controls exposed) that is instructed to read only
that file, use no other tools, and write its raw answer to `attempt_N/response.md`. Outputs are therefore
not bit-reproducible; every raw response is preserved instead.

## Track constraints

Area track: minimise A subject to D <= 1.1 * D0.
Delay track: minimise D subject to A <= 1.25 * A0.
Syntax-only retries per proposal: 2 (not counted as proposals).
