# DESIGN.md — When does looping beat a single good prompt?

Pre-registration of experimental design. Written 2026-06-27, before any experimental
run. No results exist at the time of writing; all numbers in the Predictions section are
priors recorded in advance so they can be checked against outcomes.

**Finalized parameters (2026-06-28, still before any test run).** The "maximum
credibility" configuration was selected: R = 5 seeds; GSM8K test sample = 300 items; the
synthetic extraction task is included (not optional); all three models run
(qwen2.5:3b, qwen2.5:7b, qwen2.5-coder:7b on code). Generation prompts were tuned on
held-out dev sets and frozen before any test item was touched — see TUNING.md. config.yaml
is the authoritative record of all parameters; where the prose below says "R=3" or "150
GSM8K items" or "extraction optional", the finalized values above supersede it.

The question this experiment answers:

> When does running an LLM in a loop actually beat a single good prompt — and is the
> extra cost worth it?

The design is adversarial to its own thesis. The goal is a result a sceptic cannot
dismiss, not a result that flatters loops. Every choice below is made to remove ways the
comparison could be rigged in favour of iteration.

---

## 0. TL;DR of the bet (recorded in advance)

We expect to find that a loop reliably beats a strong single prompt only when a real,
*deployable* external verifier exists (code unit tests, JSON-schema validation). Even
then, we expect most of the gain to come from **verification plus retries**, which is
best-of-N, not from **refinement** — at the model sizes tested we predict refine and
resample are statistically indistinguishable. We expect self-refinement with no external
signal (L1) to *not* reliably beat a single prompt and sometimes to hurt. We expect that
on a cost-adjusted basis (pass rate per 1k tokens) the single prompt usually wins, because
the accuracy a loop buys is small relative to the 2–4x token multiplier it pays. The one
clearly worthwhile deployable iteration win we expect is self-consistency (a best-of-N,
not a loop) on math.

If that bet is right, the honest headline is: *"running it in a loop" is rarely the right
lever; "having a verifier and sampling against it" is — and that is best-of-N, not
refinement.* If it is wrong, the data will say so and we will report that instead.

---

## 1. Conditions

Same model, same task, same decoding settings. Only the strategy changes.

### P — Single prompt
One tuned prompt, one model call. Chain-of-thought is allowed and encouraged inside that
single call (think step by step, then give a clearly delimited final answer). This is a
genuine, well-engineered prompt (role, explicit output contract, in-context exemplars,
an instruction to self-check before answering), never a strawman. The exact frozen prompt
text ships in the repo.

### L1 — Self-refine loop, no oracle
Generate, then have the model critique its **own** answer with a generic critique prompt,
then revise. Up to `K1` rounds. The critique prompt contains **no external correctness
signal of any kind** — no tests, no verifier output, no gold answer, no hint about whether
the answer is right. The model is only asked to look for its own mistakes. This is the
faithful Self-Refine setup (separate feedback and refine steps). The model may self-
terminate ("no changes needed") and we log how often it does.

### L2 — Verifier loop
Generate, run a **real external programmatic verifier**, and if it fails, feed back
**only the realistic error** (failing test name + message, validator error, or a bare
incorrect/correct signal where that is all a real checker yields). Revise. Repeat until
pass or `K2`. The verifier **never** leaks the gold answer, the canonical solution, or any
held-out test into the feedback. The exact feedback string format is fixed below and the
literal strings are logged for every call.

### N — Best-of-N, compute-matched baseline
Sample `N` independent attempts from the **P** prompt, then select one. `N` is set to
match the average number of model calls the loop used, so model-call compute is equal.
Two selectors:

- **verifier-select** (`N_v`): the fair competitor to L2. Use the same external verifier
  L2 uses to pick a passing sample. This is "resample against the checker until one
  passes, max N tries" — identical stopping rule to L2, the only difference being that a
  failed attempt is discarded and resampled rather than refined.
- **self-select / majority** (`N_s`): the fair competitor to L1. No external signal.
  Math/extraction use majority vote over normalized answers (self-consistency). Code uses
  an LLM-as-selector call (the model picks the best candidate; no tests shown), because
  majority vote over free-form code is ill-defined.

Critically, all N samples are drawn **once** as a pool, and best-of-n is then computed for
every n from 1 to the pool size by exact subsampling. P is best-of-1 nested in the same
pool. This is statistically cleaner than separate runs per N and gives the full accuracy-
vs-budget curve almost for free.

### Per-item model-call budgets (frozen)

| Condition | Calls per item | Notes |
|---|---|---|
| P | 1 | one generation |
| L1 | 1 + up to `2·K1` | init + per round: critique (1) + revise (1); may self-stop early |
| L2 | 1 + up to `K2` | init + per round: revise (1); verifier run between rounds is not a model call; early-stop on pass |
| N pool | `M` generations | covers P (=bo1), `N_v` and `N_s`; selection cost below |
| `N_s` selection | +1 (code only) | LLM-as-selector; math/extraction selection is free counting |

Frozen values: `K1 = 2` (L1 max 5 calls), `K2 = 3` (L2 max 4 calls), `M = 5` (pool covers
matched N for both loops; pass@1..5 curves). Rationale for `M=5`: it is large enough to
compute-match the more call-hungry loop (L1, up to 5 calls) while bounding cost.

A deliberate, disclosed asymmetry: L1 spends roughly half its calls producing critiques,
so at an equal model-call budget best-of-N (`N_s`) gets more candidate answers than L1 gets
refinement rounds. That is the real cost of self-critique and we surface it rather than
hide it.

---

## 2. Deployable vs Oracle — the central honesty frame

A verifier is only a fair, real-world iteration signal if it is available at inference time
in deployment. This splits the conditions into two kinds, and conflating them is the most
common way these comparisons cheat.

- **Deployable verifier**: exists at inference without the gold answer — unit tests, a
  schema validator, a compiler, an executor. Iterating against it is a real strategy a
  practitioner could ship.
- **Oracle verifier**: comparison to the gold answer. Not available in deployment (if you
  had the answer you would not be asking). Iterating against it measures an *upper bound*,
  not a shippable system.

We label every condition per task:

| Task | P | L1 | L2 | N_v | N_s | Notes |
|---|---|---|---|---|---|---|
| Code (HumanEval) | deploy | deploy | **deploy** | **deploy** | deploy | tests ship; graded on held-out tests |
| Math (GSM8K) | deploy | deploy | **ORACLE** | **ORACLE** | deploy | no deployable checker exists; L2/N_v use gold = upper bound |
| Extraction (synthetic) | deploy | deploy | **deploy** | **deploy** | deploy | schema validator ships; checks structure, not value correctness |

Consequences we commit to up front:

- For **math**, L2 and N_v are reported explicitly as the *oracle upper bound* on what any
  iteration-with-a-checker could achieve, and are never described as a deployable win. The
  deployable math story is P vs L1 vs N_s (self-consistency), which uses no gold at
  inference.
- For **code**, the deployable verifier (the tests the loop sees) is deliberately *not*
  the grading tests (Section 4). A response can pass the loop's tests and still fail
  grading — exactly as shipped tests are imperfect in real life.
- For **extraction**, the schema validator is deployable but can only catch structural
  errors (missing keys, wrong types, invalid enums), never wrong values. This is a feature:
  it shows that a verifier only helps as far as it can see.

---

## 3. Tasks, data, splits, and exact test sizes

Declared before running. Item ids for every split are saved to the repo.

### Code — HumanEval (primary), MBPP (optional secondary)
- Verifier source: the assert-based tests shipped with each problem.
- **Prompt tuning (dev):** done on **MBPP** (sanitized train/validation split), a
  *different* dataset, so the HumanEval test set is never touched during tuning. If MBPP is
  unavailable, fall back to a seeded 14-problem dev carve of HumanEval, disjoint from test.
- **Final test:** all **164** HumanEval problems (>=150; no sampling needed).

### Math — GSM8K
- **Prompt tuning (dev):** a seeded 50-item sample of the GSM8K **train** split.
- **Final test:** a seeded **150**-item random sample of the official GSM8K **test** split.
  Sampling seed `12345`; the 150 ids are saved before running.

### Extraction — synthetic, schema-validated (optional, runs only if time permits)
- A seeded generator emits documents (e.g. invoice/resume-style records) from templates
  with randomly filled fields; the gold record is known by construction, so there is zero
  labeling noise and zero pretraining contamination. The JSON schema is exact.
- **Dev:** 50 generated items. **Test:** 150 generated items. Generator seed saved.
- Disclosed limitation: templated documents may be easier than real ones; this task is a
  controlled illustration of structural-verifier ceilings, not a benchmark claim.

### Tuning protocol (applies to all prompts, all conditions)
All prompts — P, the L1 critique/revise prompts, the L2 revise prompt, the N_s selector —
are tuned on the **dev** split with **equal effort** (a fixed budget of at most 5 manual
iterations each, on dev only), then **frozen** and copied verbatim into the repo before any
test run. We never look at test items while tuning. Tuning the loop prompts as hard as the
P prompt is a fairness requirement: a weak P or a weak loop prompt both invalidate the
comparison.

---

## 4. Verifiers, graders, and the exact feedback strings

### Code
- **Held-out split (leakage guard).** For each HumanEval problem, the assert set is
  partitioned by a fixed seed into a **loop set** (drives L2 and N_v) and a **held-out set**
  (grading only). The loop never sees held-out tests. Grade = passes **all** held-out
  tests. Problems with fewer than 2 asserts are dropped and logged (so a held-out set is
  always non-empty). A secondary "ship-the-tests" number (loop sees all tests, graded on
  the same) is reported only as a clearly-labeled optimistic sensitivity check.
- **L2 feedback string** = exactly what a test runner emits: the failing assert
  expression, the raised exception type and message, and any captured stdout/stderr,
  truncated to a fixed character budget. This reveals expected values of *loop-set* tests
  only — never held-out tests, never the canonical solution. The literal string is logged
  so a reader can see precisely what information crossed the boundary.
- **N_v selection** uses the loop set; the selected sample is then graded on the held-out
  set. So N_v can select a sample that passes the loop tests but fails grading — a faithful
  model of imperfect shipped tests.

### Math
- **Answer extraction.** The prompt requires a final line `Answer: <value>`. The parser
  takes that value; if absent, it falls back to the last number in the output. Gold is the
  value after `####` in GSM8K. Matching normalizes commas, currency symbols, surrounding
  text, and integer/decimal equivalence, with an exact numeric compare and zero tolerance
  for different magnitudes.
- **L2 feedback string** (oracle condition): a bare `The submitted final answer is
  incorrect. Re-examine your reasoning and try again.` No gold, no hint, no partial
  credit. This is the only honest verifier signal for math that does not leak the answer:
  a single correct/incorrect bit.
- Parse-failure rate is reported per condition; a correct-but-unparseable answer is a
  graded failure and is logged as such.

### Extraction
- **Deployable verifier (what L2/N_v see):** JSON-schema validation — well-formed JSON,
  required keys present, correct types, valid enums. Feedback = the validator's error
  messages, which reference structure only, never gold values.
- **Grader:** normalized exact match of every field against the gold record. A response can
  pass schema validation and still be graded wrong (hallucinated or mis-copied values).

### Feedback separation, stated plainly
- L1 receives **zero** external correctness signal. Its critique is model-generated text
  about its own answer.
- L2 receives **only** the external check: a test-runner error (code), a schema error
  (extraction), or a single incorrect/correct bit (math oracle).
- Neither loop ever receives the gold answer, the canonical solution, or any held-out test.

---

## 5. Compute matching and the budget curve

This is the mechanism that makes the comparison fair, per the rule: *a loop only counts as
winning if it beats best-of-N at an equal model-call budget.*

- **Primary matching:** on **model calls**, as specified. After the run, compute the loop's
  realized mean calls per item; set the headline N to `round(mean loop calls)` and read
  best-of-N off the pool at that n. The matching *rule* is pre-registered here; the
  resulting N is data-derived and reported.
- **The budget curve** is the primary figure: accuracy vs n for n = 1..M, for both N_v and
  N_s, with the loops' realized mean-call points overlaid. This sidesteps any "why that N"
  argument by showing every n at once.
- **Best-of-n estimators (computed exactly from the M-sample pool):**
  - `N_v`, deployable-verifier case: expected held-out pass of the sample the verifier
    selects among n random draws, averaged over all `C(M,n)` subsets (and over orderings
    where selection depends on order). This properly penalizes an imperfect verifier and
    does **not** reduce to textbook pass@k.
  - `N_v`, oracle case (math): verifier = grader, so it reduces to the unbiased pass@k
    estimator `1 - C(M-c, k)/C(M, k)` where c of M samples pass.
  - `N_s`: expected grade of the selected/majority sample over n random draws, averaged
    over subsets. The LLM-selector hit-rate (how often it picks a passing candidate when
    one exists) is reported separately.
- **Token-matched robustness check.** Because loop calls accumulate context and therefore
  cost more tokens per call than a fresh best-of-N sample, equal *calls* is not equal
  *tokens* — and matching on calls is, if anything, generous to the loop. We therefore also
  report a token-matched best-of-N (largest n whose pool tokens ≤ loop tokens) as a
  secondary check, and the per-token metric below as the truly cost-fair view.
- **Context policy (frozen).** `num_ctx = 4096`. Loop calls include history but are capped
  at the context window; when exceeded, the oldest refinement rounds are dropped first, the
  original task and system prompt are always retained, and every truncation is logged with
  the number of rounds that fit.

---

## 6. Models and decoding

Config-driven model list so sizes can be added or swapped. Run locally via Ollama
(OpenAI-compatible endpoint, `http://localhost:11434/v1`).

| Role | Model | Scope |
|---|---|---|
| small | `qwen2.5:3b` | all tasks |
| mid | `qwen2.5:7b` | all tasks |
| code (optional) | `qwen2.5-coder:7b` | code task only |

Same family at two sizes so scale is the only thing that changes. **No thinking/reasoning
models** (no DeepSeek-R1, no Qwen3 thinking mode) — plain instruct models so the only
iteration is the one we add and token counts stay clean.

Decoding (frozen, logged on every call):
- `temperature = 0.7` for **all** generation calls in all conditions, so every condition is
  stochastic, supports multi-seed variance, and best-of-N has real diversity. P at
  `temperature = 0` (greedy) is additionally reported as a single reference point.
- `top_p = 0.9`, `top_k` fixed and logged. `num_ctx = 4096`.
- **Seeds.** Each generation's Ollama `seed` is derived deterministically as
  `hash(experiment_seed, item_id, sample_index, role)` so that the M pool samples differ
  from each other, runs are reproducible, and the loop's calls are seeded too.
- Reproducibility caveat, disclosed: llama.cpp/Metal decoding is not guaranteed bitwise
  deterministic across runs even with a fixed seed. This is precisely why we run multiple
  seeds and report variance rather than relying on exact reproduction. We claim statistical
  reproducibility, not bitwise.

Pinning: record model name + manifest digest (`ollama show`), `ollama --version`, and the
full resolved config with every run.

---

## 7. Metrics

All computed from logged runs; none estimated or hand-edited.

**Accuracy**
- Pass rate per cell (strategy x task x model), graded as in Section 4.
- Reported as mean over seeds with a 95% CI (Section 8).

**Cost (the "is it worth it" half)**
- Total prompt + completion tokens, pulled from Ollama response metadata
  (`prompt_eval_count`, `eval_count`) for **every** call — including all loop iterations,
  all critique/selector calls, and **all discarded best-of-N samples**. Loops and best-of-N
  are charged for their full token use; nothing is free.
- Tokens per item; prompt/completion split; wall-clock per item (secondary, see threats).
- **Primary cost-efficiency metric: pass rate per 1k total tokens**, with CI.
- Marginal cost of a win: tokens spent per additional solved item over P.

**Iteration accounting**
- Iterations-to-success distribution (histogram); K-hit rate (fraction still failing at the
  cap); L1 self-stop rate (including self-stop at round 0); regression rate (item correct at
  the initial draft, wrong after refinement); for L2, verifier-pass-but-held-out-fail rate
  (overfit to loop tests).

**Errors and dropped items**
- Timeouts, crashes, and parse failures are logged and counted, never silently dropped. A
  timeout or crash counts as a failure for that item and is reported as such.

---

## 8. Statistics

- **Seeds:** R = 3 minimum per cell (extended to 5 on the cheapest cells if time allows).
  Never a single run.
- **Accuracy CI:** for each cell, mean pass rate over the R seeds with a 95% CI. With R=3
  the seed-level interval is wide; we report it honestly and do not dress it up.
- **Significance (primary):** paired bootstrap over items. Per item, take the mean-over-
  seeds pass indicator for each condition; resample items with replacement 10,000 times;
  the statistic is the paired accuracy difference. A difference is significant if its 95%
  bootstrap CI excludes 0. Pairing is exact because both conditions see the same items.
- **Significance (secondary cross-check):** McNemar's exact test on seed-0 per-item
  pass/fail.
- **Pre-registered comparison family** (per task x model; nothing else is hypothesis-
  tested):
  1. L2 vs P
  2. L2 vs N_v (crux: does refinement beat resampling with the same verifier?)
  3. L1 vs P
  4. L1 vs N_s (crux: does self-refinement beat self-consistency/self-select?)
  5. N_s vs P
  6. N_v vs P
- **Multiple comparisons:** Holm-Bonferroni correction within each task x model family of 6,
  alpha = 0.05, two-sided.
- **Claim rule:** no "X beats Y" without a significant, correction-surviving result. If a
  comparison is null, we say "no significant difference," never "equal," and we note the
  study may be underpowered at R=3.

---

## 9. Harness validation (must pass before any scored run)

- **Code:** every canonical solution is run through both the loop-set and held-out-set
  verifiers; require 100% pass. Any canonical solution that fails indicates a broken split
  or sandbox; that item is dropped and logged. This validates the split, the runner, and
  the sandbox together.
- **Math:** a hand-built edge-case suite for the answer-checker covering `3,000` vs `3000`,
  `$3000`, `3000.0`/`3000.00`, negatives, fractions vs decimals, units ("12 apples"),
  trailing punctuation, answer embedded in prose, and clear non-matches (`3000` vs
  `30000`). Require **zero false positives** on this suite before running; report the
  suite's false-positive and false-negative rates and the exact normalization rules.
- **Extraction:** a known-good record validates and grades as correct; known-bad records
  fail validation for the expected reason and grade as wrong.
- **Sandbox:** confirm the guards fire — an infinite loop hits the timeout, a large
  allocation hits the memory cap, output is captured, and a crash in candidate code is
  caught as a test failure rather than taking down the harness.
- **Token metadata:** confirm `prompt_eval_count`/`eval_count` are present and sane on a
  known short prompt before trusting them for accounting.

---

## 10. Sandbox for model-generated code

Each candidate solution plus its tests runs in a fresh `subprocess` with: a wall-clock
timeout (default 10s), a CPU-time limit and address-space cap via `resource.setrlimit`,
output captured, all exceptions caught, and execution in a throwaway temp directory.
Timeouts and crashes are test failures, logged, never silent.

Disclosed limitation: true sandboxing on macOS without a container/VM is limited. We use
process isolation, resource limits, and timeouts, which are adequate for benign benchmark
code from a benign model on benign tasks, but are not a defense against deliberately
hostile code. The generated code here is neither. Network is not firewalled at the process
level on macOS; the tasks require no network and none is provided in the environment.

---

## 11. Data logging, JSONL schema, reproducibility

Every prompt, completion, and verifier result is saved so anyone can re-derive every
number. Two JSONL streams per run.

**`calls.jsonl`** — one record per model call:
```
run_id, ts, task, model, model_digest, strategy, item_id, seed, role
(generate|critique|revise|select), iter_index, sample_index, temperature, top_p, top_k,
num_ctx, prompt, completion, prompt_eval_count, eval_count, latency_ms, truncated_rounds
```

**`outcomes.jsonl`** — one record per (item, strategy, seed):
```
run_id, task, model, strategy, item_id, seed, passed (held-out grade), n_calls,
total_prompt_tokens, total_completion_tokens, iters_to_success, hit_cap, self_stopped,
regressed, verifier_passed_but_graded_fail, parse_failed, timed_out, errored,
verifier_feedback_log (list of literal strings), selected_sample_index
```

Each run directory also stores: the resolved YAML config, the frozen prompt templates, the
saved split item-id lists, `ollama --version`, the model digest, and `pip freeze`. No git
is used by the harness; version control is handled externally.

---

## 12. Failure analysis

- **Automatic, all items:** format/parse error, timeout/crash, regression (loops),
  verifier-false-negative (graded wrong while gold passes — should be ~0 after Section 9),
  and for L2 verifier-pass-but-held-out-fail.
- **Manual, fixed sample:** a seeded random sample of 30 failures per cell, hand-labeled by
  the author against a pre-registered rubric: {misunderstood / wrong approach, arithmetic
  or logic slip, format error, incomplete or gave up / refused, correct but verifier
  rejected, timeout/crash, regression}. No LLM-as-judge is used here — the subjective
  categories are labeled by a human, the objective ones programmatically. (The forbidden-
  list rule against LLM-judge where a programmatic check exists is honored throughout; the
  only LLM-as-selector use is N_s code selection, which is a strategy under test, disclosed,
  and reported with its hit-rate, not a measurement instrument.)
- Special attention to two honest downside metrics: the **regression rate** (refinement
  breaking a correct draft) and the **verifier-pass-but-graded-fail** rate (overfitting to
  the loop's tests).

---

## 13. Pre-registered predictions

Recorded 2026-06-27, before any run. Point estimate with an approximate range. These are
our-harness numbers (T=0.7, held-out grading for code, strict parse for math), not official
leaderboard numbers, and they are deliberately falsifiable. Being wrong here is expected and
is the point of pre-registration.

### Code — HumanEval (all conditions deployable)

| Strategy | qwen2.5:3b | qwen2.5:7b | vs P |
|---|---|---|---|
| P | 0.55 [0.45–0.65] | 0.68 [0.58–0.78] | — |
| L1 | 0.53 [0.43–0.63] | 0.69 [0.59–0.79] | ~0, slight harm at 3b |
| L2 | 0.67 [0.57–0.77] | 0.76 [0.66–0.84] | +0.12 / +0.08, significant |
| N_v (matched) | 0.68 [0.58–0.78] | 0.78 [0.68–0.86] | +0.13 / +0.10, significant |
| N_s (matched) | 0.58 [0.48–0.68] | 0.73 [0.63–0.81] | +0.03 / +0.05 |

Head-to-head bets (code):
- **L2 vs N_v: not significant** at either size. Slight edge to N_v at 3b (~ -0.02 for
  L2), slight edge to L2 at 7b (~ +0.02). The crux call: refinement does not beat
  resampling against the same verifier at these sizes.
- L1 vs N_s: N_s > L1, ~ -0.05 for L1, likely significant at 7b.
- Regression rate (L2): ~3–6%. Verifier-pass-but-held-out-fail (L2): ~5–12%.

### Math — GSM8K (P, L1, N_s deployable; L2, N_v ORACLE)

| Strategy | qwen2.5:3b | qwen2.5:7b | label | vs P |
|---|---|---|---|---|
| P | 0.62 [0.52–0.72] | 0.80 [0.72–0.88] | deploy | — |
| L1 | 0.60 [0.50–0.70] | 0.79 [0.70–0.87] | deploy | ~0 to -0.03 |
| N_s (self-consistency) | 0.68 [0.58–0.78] | 0.85 [0.78–0.91] | deploy | +0.06 / +0.05, significant |
| L2 | 0.72 [0.62–0.82] | 0.88 [0.81–0.93] | ORACLE | upper bound only |
| N_v (pass@n) | 0.80 [0.70–0.88] | 0.93 [0.87–0.97] | ORACLE | upper bound only |

Head-to-head bets (math):
- Deployable: **N_s > P > L1**. Self-consistency is the real deployable win; self-refine is
  not and may slightly hurt (consistent with prior findings that LLMs do not reliably self-
  correct reasoning without an external signal).
- Oracle: **N_v > L2**, significant — even with a perfect checker, resampling beats
  telling-it-it's-wrong-and-retry, because a bare incorrect bit gives no guidance. Reported
  strictly as an upper bound, not a deployable claim.

### Extraction — synthetic (optional; all deployable)
- P ~0.70 (3b) / ~0.85 (7b). L2 and N_v add a modest +0.05–0.10 by catching structural
  errors but cannot fix wrong values; L2 ≈ N_v; L1 ≈ P; N_s small positive. Cost-adjusted P
  likely best. The point of this task is to show the verifier's ceiling is bounded by what
  it can check.

### Cost-adjusted (pass rate per 1k tokens) — the "worth it" call
- Loop token cost ≈ 2.5–3.5x P; matched best-of-N similar by construction.
- **On code:** raw-accuracy ranking {N_v ≈ L2} > N_s > P > L1; cost-adjusted ranking
  P >= {N_v ≈ L2} > {N_s, L1}. The loop buys ~+0.10 accuracy at ~3x tokens, so per-token
  efficiency favors the single prompt unless maximum pass rate is the goal and a real
  verifier exists.
- **On math (deployable):** N_s best on raw accuracy; on per-token, P is roughly tied with
  or slightly ahead of N_s. The +0.05 from self-consistency costs ~Nx tokens.

### Iteration accounting bets
- L2 iters-to-success (among eventual passes): median 1, ~80% by iter 2; diminishing returns
  after. K-hit rate roughly tracks the residual failure rate.
- L1 self-stop rate non-trivial; self-stop at round 0 occurs and is reported as an honest
  "model declines to refine" outcome rather than a bug.

### Scaling bet (3b → 7b)
- Iteration's marginal benefit **decreases** as the base model improves (less headroom). The
  refine-vs-resample gap moves slightly toward refinement with size, but we predict it stays
  statistically indistinguishable at both sizes tested.

### Falsification rules (decided in advance)
- "Loop beats prompt" requires a positive delta that survives Holm correction.
  A cost-effective win additionally requires a positive cost-adjusted delta.
- "Refinement adds value beyond resampling" requires L2 > N_v (or L1 > N_s) significant. If
  not, we conclude the gain is from verifier + retries, not refinement.
- Null and negative results are reported as prominently as positive ones.

---

## 14. Threats to validity

1. **Math verifier is not deployable.** Comparison to gold is not available at inference.
   Mitigation: L2/N_v on math are labeled ORACLE and reported only as upper bounds; the
   deployable math story is P/L1/N_s.
2. **Test leakage / overfitting to the loop's tests (code).** Mitigation: grade on a held-
   out test split the loop never sees; report verifier-pass-but-held-out-fail rate. A
   "ship-the-tests" variant is reported only as a labeled optimistic sensitivity check.
3. **Equal calls is not equal tokens.** Loop calls accumulate context, costing more tokens
   per call, so call-matching is generous to the loop. Mitigation: report per-token metrics
   and a token-matched best-of-N; state the direction of the bias.
4. **Small/local models may not represent frontier behavior.** Refinement quality is likely
   higher in larger models. Mitigation: disclose; frame results as the small/local regime
   (itself a real deployment context); use the 3b→7b trend as the only in-study scaling
   handle and extrapolate cautiously.
5. **Prompt-tuning bias.** Tuning P harder than the loop prompts (or vice versa) would rig
   the result. Mitigation: equal, capped tuning effort on dev for every prompt; freeze and
   publish all prompts.
6. **Pretraining contamination of the benchmarks.** qwen2.5 likely saw GSM8K/HumanEval.
   This inflates absolute numbers but affects all conditions equally, so relative
   comparisons (our focus) survive. Mitigation: emphasize deltas, not leaderboard numbers;
   include the contamination-free synthetic extraction task.
7. **N selection and stopping rules could favor one side.** Mitigation: pre-registered
   rules; report the full budget curve so every n is visible.
8. **Multiple comparisons.** Mitigation: Holm correction over a small pre-registered family.
9. **Few seeds, wide CIs, underpowered.** Mitigation: R>=3 (5 where feasible); report CIs
   honestly; call nulls "no significant difference," not "equal."
10. **Answer-parsing brittleness.** A correct-but-misparsed answer is a false negative and
    could hit conditions unevenly. Mitigation: a validated parser (Section 9), a required
    answer format, and per-condition parse-failure reporting.
11. **LLM-as-selector reliability (code N_s).** It is an LLM judging among self-generated
    candidates. Mitigation: disclose; report its hit-rate (picks a passing candidate when
    one exists); randomize candidate order.
12. **Context truncation in long loops** changes behavior. Mitigation: a frozen truncation
    policy, logged on every occurrence.
13. **Wall-clock noise** (thermal throttling, background load on a Mac). Mitigation:
    primary cost metric is tokens (deterministic); wall-clock is secondary; runs are serial
    with one model resident at a time.
14. **Decoding nondeterminism even with a seed.** Mitigation: multiple seeds and reported
    variance; we claim statistical, not bitwise, reproducibility.
15. **Dataset narrowness.** Results bound to verifiable code, grade-school math, and
    structured extraction. We will not overclaim to "all tasks."
16. **"Strong P" is subjective.** A sceptic may believe a better P exists. Mitigation: P
    uses established best practices and is published in full for critique; the design fixes
    P's structure in advance.
17. **L1 self-stop at round 0** could make L1≈P trivially. This is real behavior, not a
    bug; reported as a self-stop-rate finding.
18. **Token accounting completeness.** Discarded best-of-N samples and critique/selector
    calls must be counted. Mitigation: every call is logged and summed; validated in
    Section 9.

---

## 15. Scope, runtime, and what gets cut under time pressure

Core grid (committed): {HumanEval, GSM8K} x {qwen2.5:3b, qwen2.5:7b} x {P, L1, L2, N} x 3
seeds x test sizes above. Order-of-magnitude estimate: low tens of thousands of model
calls; runnable over a few nights on the target Mac, 3b first (faster) to de-risk.

If time is short, cut in this pre-declared order, reporting whatever completes with no
cherry-picking: (a) the optional extraction task, (b) `qwen2.5-coder:7b`, (c) extension
from 5 seeds back to the 3-seed floor. The test sizes, K values, and the four conditions
are not cut.

---

## 16. Repository layout and config (forward reference to Phase 2)

```
config.yaml            models, tasks, strategies, K1/K2/M, decoding, seeds, paths
run.py                 single cell: --strategy --task --model --seed
batch.py               driver over all combinations
strategies/            p.py, l1_selfrefine.py, l2_verifier.py, n_bestofn.py
verifiers/             code_tests.py (sandbox), gsm8k_checker.py, schema_validator.py
tasks/                 loaders + split files for humaneval, gsm8k, extraction
ollama_client.py       OpenAI-compatible client; token metadata capture; seeding
aggregate.py           JSONL -> tables (mean, CI, significance, cost-adjusted)
plots.py               accuracy w/ error bars; budget curve; iterations histogram
validate.py            Section 9 harness checks
prompts/               frozen prompt templates (committed after dev tuning)
runs/<run_id>/         calls.jsonl, outcomes.jsonl, config snapshot, env, splits
```

`run.py` example: `python run.py --strategy L2 --task humaneval --model qwen2.5:7b --seed 0`

Environment note: install into a pinned virtualenv; the host has Python 3.14, which may lag
on scientific-library wheels — Phase 2 will pin a tested interpreter (likely 3.11/3.12) and
exact library versions in the run snapshot.

---

## 17. Deliverables

1. DESIGN.md (this file) — Phase 1.
2. Codebase: runner, four strategies, verifiers, Ollama client, config, aggregation, plots.
3. A dry run on ~5 items proving the pipeline end-to-end before any full run.
4. RESULTS.md: auto-generated tables and figures, honest interpretation, a Threats to
   validity section, and an actual-vs-predicted comparison against Section 13.
5. README with exact reproduction steps.

---

## 18. Decisions you may want to override at approval

Defaults were chosen to keep the design rigorous and tractable; flag any to change before
Phase 2.

- HumanEval as the **primary** code task (MBPP secondary/optional).
- Code grading on a **held-out test split** the loop never sees (vs the optimistic ship-
  the-tests variant).
- GSM8K L2/N_v labeled **ORACLE** (upper bound), not deployable.
- `K1=2`, `K2=3`, pool `M=5`; `T=0.7`; `R=3` seeds (5 where feasible).
- Test sizes: HumanEval all 164; GSM8K 150-item seeded sample; extraction optional/synthetic.
- Code prompt tuning on **MBPP** so HumanEval test is never touched during tuning.
- L1 modeled as faithful Self-Refine (separate critique + revise calls per round).
