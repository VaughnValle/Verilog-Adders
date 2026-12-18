# Project 2 — Yosys-guided optimization of CSkipA16 and KSA16

[Read the report (PDF)](report.pdf) · [Markdown source](report.md) · [Experiment environment](environment.md)

Section 12 of the report replays all 20 saved responses in a temporary copy. Use that procedure
to verify the submitted run without overwriting the recorded results or explanations. The commands
below describe the original workflow for a new experiment.

The experiment starts from the two verified 16-bit adders of Project 1 and explores area/delay with an LLM–Yosys loop.
A candidate is accepted only after it compiles, passes the frozen 1,000+-vector regression, is proven
formally equivalent to its frozen baseline, and passes the architecture guard; only then is it
synthesized. See `environment.md` for the frozen experiment contract, tool versions, the Liberty checksum,
and the two documented additions to the PDF's Yosys templates.

```
Project2/
  environment.md            versions, checksums, units, constraints, deviations (generated)
  common/
    config.json             frozen experiment configuration (series S1)
    synth_template.ys       synthesis script (PDF template + read_liberty -lib)
    synth_template_pdf_original.ys
    equiv_template.ys       port-level equivalence (PDF template + rename -hide)
    equiv_template_pdf_original.ys
    gl_equiv_template.ys    extra: candidate RTL vs its own mapped netlist
    abc.constr              set_driving_cell BUF_X1 / set_load 10.0
    flowlib.py              regression, equivalence, synthesis, architecture guard
    parse_reports.py        fail-closed metric parser (stat -json + ABC stime -p)
    baseline.py             Phase I: freeze / verify / calibrate / measure
    run_candidate.py        Phase III/IV state machine for one candidate (prepare / evaluate)
    step.py                 advance one track by one step
    plot_pareto.py          Phase VI: summary.csv, final classification, pareto.pdf, best_*.v
    environment.py          writes environment.md
    resynth_all.py          re-synthesize everything for a new library (new series)
  CSkipA/ and KSA/
    baseline/               read-only baseline RTL, regression TB + vectors, Project 1 evidence,
                            verification, calibration, two synthesis runs, metrics.json (A0, D0)
    area_track/iter_NN/     attempt_K/{prompt.md, llm_input.md, response.md, candidate.v, compile.log,
    delay_track/iter_NN/              sim.log, equiv/, synth/}, candidate.v, result.json
    summary.csv  pareto.pdf  pareto.png  best.json  best_area.v  best_delay.v
  lib/                      Liberty file (git-ignored, not redistributed)
```

## Rebuild the PDF

From `HW/Project2`, install Python-Markdown and WeasyPrint in a separate environment.
The reference PDF uses Open Sans and DejaVu Sans Mono. The builder reads the edited Markdown and
both Pareto PNG files. It leaves the measurements and report source unchanged.

```bash
python3 -m venv /tmp/project2-report-venv
/tmp/project2-report-venv/bin/python -m pip install Markdown==3.11.4 WeasyPrint==70.0
/tmp/project2-report-venv/bin/python common/make_report_pdf.py
```

## Reproduce

Requirements: Yosys 0.66 (with ABC), Icarus Verilog 13, Python 3 with matplotlib, and
`lib/NangateOpenCellLibrary_typical.lib` (SHA-256 in `environment.md`). Run from `HW/Project2`:

```bash
python3 common/baseline.py freeze        # copy Project 1 RTL + evidence, build the fixed regression TB
python3 common/baseline.py verify        # regression + self-equivalence + guard on both baselines
python3 common/baseline.py calibrate     # natural delay without -D -> fixes delay_ps (220 ps here)
python3 common/baseline.py measure       # two synthesis runs per baseline, determinism check, A0/D0
python3 common/environment.py            # environment.md

# one LLM proposal (repeat per track/iteration):
python3 common/step.py CSkipA area       # evaluates the pending iteration, prepares the next prompt
#   -> give attempt_K/llm_input.md to the LLM, save its raw answer as attempt_K/response.md
python3 common/step.py CSkipA area       # evaluate it (compile -> regression -> equiv -> guard -> synth)

python3 common/plot_pareto.py            # summary.csv, pareto.pdf, best_area.v / best_delay.v
python3 common/prefix_depth.py KSA/*_track/iter_*/candidate.v   # measured prefix cells / depth
python3 common/explain.py --missing      # candidates still lacking the student-authored explanation
python3 common/explain.py KSA delay 4 "your explanation"
python3 common/make_report.py            # report.md skeleton with all tables (won't overwrite edits)
```

Re-check any single candidate by hand, e.g. the equivalence of CSkipA area iteration 0:

```bash
yosys -q -l /tmp/equiv.log CSkipA/area_track/iter_00/attempt_0/equiv/equiv_run.ys
```
