# Project 1 — Carry Skip (CSkipA) and Kogge–Stone (KSA), 8 → 16 bits

Source designs (from the parent repository):
`Carry Skip Adder/CSkipA8.v`, `Kogge-Stone Adder/KSA8.v`.

```
Project1/
  CSkipA/  KSA/                 one directory per architecture (identical layout)
    arch.json                   top module name + width used by the flow
    source_architecture_analysis.md     (student-written, Phase I)
    adder16_spec.md             current spec (student-written, Phase II)
    spec_versions/              every spec revision + reason
    prompts/                    every LLM prompt / raw response (+ request metadata)
    rtl_iterations/             rtl_iter_N.v, every attempt
    smoke_verification/         FIXED smoke testbench + per-iteration outputs
    final_adder16.v             accepted RTL
    test_patterns_initial.json  LLM-only patterns (no coverage feedback)
    testbench/                  stimulus TB (per iteration), final + stress TBs
    coverage/                   Covered reports, uncovered targets, coverage_history.json
    test_patterns_optimized.json / test_patterns_with_golden.json
    bug_experiment/             buggy RTL, baseline vs optimized results
    logs/                       compile / smoke / coverage / final / stress logs, rtl_trajectory.json
  scripts/                      flow.py (driver), llm.py, tbgen.py, covparse.py, audit.py
  golden_model.py, test_golden_model.py   shared reference model + its validation
  llm_config.json               non-secret LLM settings (model, base URL, seed)
  notes/study_guide.md          teaching notes (not a deliverable)
```

## Setup

- Icarus Verilog 13 (`iverilog`, `vvp`), Python 3.10+, no Python packages needed.
- Covered (built from `github.com/chiphackers/covered`, version string `covered-20090802`):
  ```bash
  git clone --depth 1 https://github.com/chiphackers/covered.git && cd covered
  ./configure --prefix=$HOME/.local --without-tcltk \
    CFLAGS="-O2 -std=gnu89 -fcommon -Wno-implicit-function-declaration -Wno-incompatible-pointer-types -Wno-int-conversion"
  make -C src covered && cp src/covered ~/.local/bin/
  ```
  Icarus 13 writes `$comment … $end` into the VCD body, which Covered cannot parse; the flow
  strips those lines (`grep -v '^\$comment'`) before scoring.
- LLM: set `PORTKEY_API_KEY` (or put the key in `HW/portkey_api.txt`, which is git-ignored)
  and fill `llm_config.json`. Check with `python3 scripts/flow.py versions` and `python3 scripts/llm.py`.
  If the API is unavailable, `LLM_MODE=manual` writes each prompt to `prompts/*_prompt.md` and
  reads your pasted answer from `prompts/*_response.md`.

## Reproduce (run from `HW/Project1`, once per architecture `A` = `CSkipA` or `KSA`)

```bash
python3 test_golden_model.py                      # validate the oracle
python3 scripts/flow.py smoke-tb A                # fixed smoke TB (already generated)
python3 scripts/flow.py rtl A                     # Phase III generate/compile/smoke/repair (<=5 iters)
python3 scripts/flow.py audit A                   # automated part of the architecture audit
python3 scripts/structure_check.py A              # spec-conformance check (also run inside `rtl`)
python3 scripts/funccov.py CSkipA <patterns.json> # CSkipA near-skip functional coverage (also run inside `cov`)

# Spec-precision experiment (separate; never touches final_adder16.v)
python3 scripts/make_prose_spec.py A              # strip code blocks + tables from spec v1
python3 scripts/flow.py rtl A --spec experiments/prose_only/adder16_spec_prose_only.md --tag prose_only
python3 scripts/flow.py patterns A                # Phase IV initial LLM patterns
python3 scripts/flow.py cov A --iter 0            # Phase V baseline coverage
python3 scripts/flow.py refine A --iter 1         # Phase V coverage-guided round 1 (repeat 2..5)
python3 scripts/coverage_table.py A               # coverage_history.md table for the report
python3 scripts/flow.py golden A                  # Phase VI golden labels + final self-checking TB
python3 scripts/flow.py stress A --n 1000 --seed 2026
python3 scripts/flow.py bug A --buggy bug_experiment/buggy_adder16.v   # Phase VII

# Report PDF (one-time setup: python3 -m venv ~/.local/share/project1-report-venv
#                             ~/.local/share/project1-report-venv/bin/pip install markdown)
~/.local/share/project1-report-venv/bin/python scripts/make_report_pdf.py   # -> Project1_Report.pdf
```

Exact commands executed (iverilog / vvp / covered) are appended to the logs in each `logs/` folder.
