# Loops vs. Prompt

An honest, reproducible experiment on a single question:

> When does running an LLM in a loop actually beat a single good prompt — and is the
> extra cost worth it?

Four strategies are compared on the same model and task, changing only the strategy:

- **P** — one strong single-call prompt (chain-of-thought allowed).
- **L1** — self-refine loop with no external signal (generate, self-critique, revise).
- **L2** — verifier loop (generate, run a real external verifier, feed back only the error, revise).
- **N** — compute-matched best-of-N, with verifier-select (fair vs L2) and self/majority-select (fair vs L1).

The full method, including pre-registered predictions and a threats-to-validity section,
is in [DESIGN.md](DESIGN.md). Read it first.

## Setup

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

Install [Ollama](https://ollama.com), start the server, and pull the models:

```bash
ollama serve &                 # if not already running
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b
ollama pull qwen2.5-coder:7b   # optional, code task only
```

Models, budgets, seeds, and decoding are all in [config.yaml](config.yaml).

## Get the data

```bash
./.venv/bin/python fetch_data.py
```

Downloads HumanEval and GSM8K (and MBPP for code prompt tuning) into `data/` via stdlib
HTTP — no `datasets` dependency.

## Validate the harness (run before any experiment)

```bash
./.venv/bin/python validate.py
```

Checks that every HumanEval canonical solution passes both test splits, that the GSM8K
answer-checker has zero false positives on an edge-case suite, that the code sandbox
catches timeouts and crashes, and that the extraction validator works. It also writes
`data/humaneval_extra_drops.json` (problems whose canonical solution fails the
reconstructed split, excluded from the experiment).

## Dry run (prove the pipeline end-to-end)

Dry runs write to a separate `runs_dry/` directory so they never mix into the full results.

```bash
./.venv/bin/python batch.py --models qwen2.5:3b --tasks gsm8k humaneval \
    --strategies P L1 L2 N --seeds 0 1 --limit 5 --runs-dir runs_dry
./.venv/bin/python aggregate.py --runs-dir runs_dry --out reports_dry
./.venv/bin/python plots.py --in reports_dry/summary.json --out reports_dry
./.venv/bin/python failure_analysis.py --runs-dir runs_dry --out reports_dry
./.venv/bin/python make_results.py --in reports_dry/summary.json --figdir reports_dry \
    --out RESULTS_dry.md --label "DRY RUN (5 items/cell, pipeline proof only)"
```

## Full run

```bash
./.venv/bin/python batch.py                 # all enabled cells in runs/; resumes completed ones
./.venv/bin/python aggregate.py             # -> reports/summary.json, reports/tables.md
./.venv/bin/python plots.py                 # -> reports/fig_*.png
./.venv/bin/python failure_analysis.py      # -> reports/failure_analysis.md, failure_sample.jsonl
./.venv/bin/python make_results.py --label "FULL RUN"   # -> RESULTS.md
```

Expect the full run to take many hours; it is resumable, so stop and restart freely. Run
the 3b cells first (faster) to de-risk before committing the 7b cells.

`batch.py` skips any cell whose run directory already has `done.json`, so it is safe to
stop and restart. Run a single cell directly with:

```bash
./.venv/bin/python run.py --strategy L2 --task humaneval --model qwen2.5:7b --seed 0
```

Useful flags: `--limit N` (first N items), `--temp 0` (the greedy P reference),
`--seeds 0 1 2 3 4`, `--models`, `--tasks`, `--strategies`, `--force`.

## What gets logged

Each cell writes a directory under `runs/<run_id>/`:

- `calls.jsonl` — one record per model call: prompt, completion, true token counts
  (`prompt_eval_count`/`eval_count` from Ollama), seed, temperature, latency, context
  truncations.
- `outcomes.jsonl` — one record per item: pass/fail on the held-out grade, token totals,
  iteration counts, regressions, verifier-pass-but-graded-fail, and per-sample data for N.
- `env.json` — Python, platform, Ollama version, model digest, `pip freeze`, config snapshot.
- `items.json` — the exact item ids used and any dropped ids.
- `done.json` — completion marker for resume.

Every reported number is recomputable from these files.

## Reproducibility notes

- Per-call seeds are derived deterministically from `(experiment_seed, item_id,
  sample_index, role, iteration)`.
- llama.cpp/Metal decoding is not guaranteed bitwise-deterministic across runs even with a
  fixed seed; this is why every cell runs multiple seeds and results are reported as means
  with confidence intervals rather than relying on exact reproduction.
- Token accounting bills identical prompts the full count seen on first (uncached)
  evaluation, so prompt caching does not understate best-of-N cost.

## Layout

```
config.yaml          experiment configuration (single source of truth)
DESIGN.md            pre-registered design, predictions, threats to validity
run.py               one strategy x task x model x seed cell
batch.py             driver over all cells (resumable)
fetch_data.py        download datasets
validate.py          harness validation
aggregate.py         JSONL -> reports/summary.json + tables.md
plots.py             summary.json -> figures
failure_analysis.py  failure taxonomy + labeling export
make_results.py      summary.json + figures -> RESULTS.md
lvp/                 package: client, tasks, verifiers, strategies, stats
prompts/             frozen prompt templates
```
