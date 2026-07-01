# RESULTS

> **FULL RUN (qwen2.5 3b/7b + coder:7b; R=5; HumanEval 158, GSM8K 300, extraction 150).** Numbers below are computed from logged runs and are reproducible from the saved JSONL. Read DESIGN.md for the pre-registered method.

Outcomes aggregated: 27480 | seeds: [0, 1, 2, 3, 4] | pool M=5, K1=2, K2=3.

Strategy labels: **P** single prompt, **L1** self-refine (no oracle), **L2** verifier loop, **N_v/N_s** compute-matched best-of-N with verifier-select / self-or-majority select. On GSM8K, L2 and N_v are the ORACLE upper bound (the checker compares to the gold answer and is not deployable).


## extraction — qwen2.5:3b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 0.999 | [0.995, 1.000] | 345 | 2.891 |
| L1 | 0.999 | [0.995, 1.000] | 904 | 1.105 |
| L2 | 0.999 | [0.995, 1.000] | 345 | 2.891 |
| N_v@1 | 0.997 | [0.996, 0.999] | 345 | 2.887 |
| N_s@3 | 0.998 | [0.995, 1.000] | 1036 | 0.963 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=1 (≈ L2's tokens; L2 averaged 1.00 calls/item), N_s=3 (≈ L1's tokens; L1 averaged 2.26). Rounding L2's mean call count instead would pin N_v to 1 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L1_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L2_vs_Nv | +0.001 | [+0.000, +0.004] | 0.729 | 1.000 | no |
| L1_vs_Ns | +0.001 | [+0.000, +0.003] | 0.729 | 1.000 | no |
| Ns_vs_P | -0.001 | [-0.003, +0.000] | 0.729 | 1.000 | no |
| Nv_vs_P | -0.001 | [-0.004, +0.000] | 0.729 | 1.000 | no |

**Interpretation**

- **L2 vs P**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **L2 vs best-of-N (verifier-select), compute-matched**: no significant difference (diff +0.001, Holm p=1.000, n=150). Not distinguishable from best-of-N — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff +0.001, Holm p=1.000, n=150).
- **best-of-N (self/majority) vs P**: no significant difference (diff -0.001, Holm p=1.000, n=150).
- **best-of-N (verifier-select) vs P**: no significant difference (diff -0.001, Holm p=1.000, n=150).
- **Most cost-efficient (pass per 1k tokens)**: P (2.891); ranking P 2.891, L2 2.891, N_v@1 2.887, L1 1.105, N_s@3 0.963.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.70 | 0.999 | no |

L2 iterations-to-success: {'0': 750}; hit-cap rate 0.00; regression rate 0.00; verifier-pass-but-graded-fail 0.00.
L1 self-stop rate 0.91 (declined to revise 0.91); regression rate 0.00.

![acc extraction|qwen2.5:3b](reports/fig_acc_extraction_qwen2.5_3b.png)
![budget extraction|qwen2.5:3b](reports/fig_budget_extraction_qwen2.5_3b.png)
![iters extraction|qwen2.5:3b](reports/fig_iters_extraction_qwen2.5_3b.png)
![cost extraction|qwen2.5:3b](reports/fig_cost_extraction_qwen2.5_3b.png)

## extraction — qwen2.5:7b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 1.000 | [1.000, 1.000] | 345 | 2.895 |
| L1 | 1.000 | [1.000, 1.000] | 750 | 1.333 |
| L2 | 1.000 | [1.000, 1.000] | 345 | 2.895 |
| N_v@1 | 1.000 | [1.000, 1.000] | 345 | 2.895 |
| N_s@2 | 1.000 | [1.000, 1.000] | 691 | 1.447 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=1 (≈ L2's tokens; L2 averaged 1.00 calls/item), N_s=2 (≈ L1's tokens; L1 averaged 2.00). Rounding L2's mean call count instead would pin N_v to 1 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L1_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L2_vs_Nv | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L1_vs_Ns | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| Ns_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| Nv_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |

**Interpretation**

- **L2 vs P**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **L2 vs best-of-N (verifier-select), compute-matched**: no significant difference (diff +0.000, Holm p=1.000, n=150). Not distinguishable from best-of-N — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **best-of-N (self/majority) vs P**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **best-of-N (verifier-select) vs P**: no significant difference (diff +0.000, Holm p=1.000, n=150).
- **Most cost-efficient (pass per 1k tokens)**: P (2.895); ranking P 2.895, L2 2.895, N_v@1 2.895, N_s@2 1.447, L1 1.333.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.85 | 1.000 | no |

L2 iterations-to-success: {'0': 750}; hit-cap rate 0.00; regression rate 0.00; verifier-pass-but-graded-fail 0.00.
L1 self-stop rate 1.00 (declined to revise 1.00); regression rate 0.00.

![acc extraction|qwen2.5:7b](reports/fig_acc_extraction_qwen2.5_7b.png)
![budget extraction|qwen2.5:7b](reports/fig_budget_extraction_qwen2.5_7b.png)
![iters extraction|qwen2.5:7b](reports/fig_iters_extraction_qwen2.5_7b.png)
![cost extraction|qwen2.5:7b](reports/fig_cost_extraction_qwen2.5_7b.png)

## gsm8k — qwen2.5:3b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 0.814 | [0.796, 0.832] | 556 | 1.463 |
| L1 | 0.813 | [0.794, 0.833] | 1183 | 0.687 |
| L2 | 0.851 | [0.829, 0.872] | 1256 | 0.678 |
| N_v@2 | 0.880 | [0.870, 0.890] | 1116 | 0.789 |
| N_s@2 | 0.811 | [0.798, 0.824] | 1116 | 0.727 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=2 (≈ L2's tokens; L2 averaged 1.50 calls/item), N_s=2 (≈ L1's tokens; L1 averaged 2.01). Rounding L2's mean call count instead would pin N_v to 1 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.037 | [+0.027, +0.048] | 0.000 | 0.000 | **yes** |
| L1_vs_P | -0.001 | [-0.002, +0.000] | 0.734 | 1.000 | no |
| L2_vs_Nv | -0.029 | [-0.043, -0.016] | 0.000 | 0.000 | **yes** |
| L1_vs_Ns | +0.002 | [-0.009, +0.013] | 0.657 | 1.000 | no |
| Ns_vs_P | -0.003 | [-0.014, +0.008] | 0.571 | 1.000 | no |
| Nv_vs_P | +0.066 | [+0.051, +0.082] | 0.000 | 0.000 | **yes** |

**Interpretation**

- **L2 vs P**: significant: higher by 0.037 (95% CI [+0.027, +0.048], Holm p=0.000).
- **L2 vs best-of-N (verifier-select), compute-matched**: significant: lower by 0.029 (95% CI [-0.043, -0.016], Holm p=0.000). Best-of-N is significantly better at equal compute — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff -0.001, Holm p=1.000, n=300).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff +0.002, Holm p=1.000, n=300).
- **best-of-N (self/majority) vs P**: no significant difference (diff -0.003, Holm p=1.000, n=300).
- **best-of-N (verifier-select) vs P**: significant: higher by 0.066 (95% CI [+0.051, +0.082], Holm p=0.000).
- **Most cost-efficient (pass per 1k tokens)**: P (1.463); ranking P 1.463, N_v@2 0.789, N_s@2 0.727, L1 0.687, L2 0.678.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.62 | 0.814 | no |
| L1 | 0.60 | 0.813 | no |
| L2 | 0.72 | 0.851 | no |
| N_v@2 | 0.80 | 0.880 | yes |
| N_s@2 | 0.68 | 0.811 | no |

L2 iterations-to-success: {'0': 1221, 'hit_cap': 224, '1': 41, '2': 11, '3': 3}; hit-cap rate 0.15; regression rate 0.00; verifier-pass-but-graded-fail 0.00.
L1 self-stop rate 1.00 (declined to revise 1.00); regression rate 0.00.

![acc gsm8k|qwen2.5:3b](reports/fig_acc_gsm8k_qwen2.5_3b.png)
![budget gsm8k|qwen2.5:3b](reports/fig_budget_gsm8k_qwen2.5_3b.png)
![iters gsm8k|qwen2.5:3b](reports/fig_iters_gsm8k_qwen2.5_3b.png)
![cost gsm8k|qwen2.5:3b](reports/fig_cost_gsm8k_qwen2.5_3b.png)

## gsm8k — qwen2.5:7b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 0.885 | [0.877, 0.893] | 506 | 1.750 |
| L1 | 0.885 | [0.877, 0.893] | 1079 | 0.820 |
| L2 | 0.909 | [0.900, 0.918] | 899 | 1.011 |
| N_v@2 | 0.924 | [0.922, 0.926] | 1013 | 0.912 |
| N_s@2 | 0.885 | [0.880, 0.890] | 1013 | 0.874 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=2 (≈ L2's tokens; L2 averaged 1.30 calls/item), N_s=2 (≈ L1's tokens; L1 averaged 2.00). Rounding L2's mean call count instead would pin N_v to 1 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.024 | [+0.014, +0.035] | 0.000 | 0.000 | **yes** |
| L1_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L2_vs_Nv | -0.015 | [-0.025, -0.005] | 0.001 | 0.006 | **yes** |
| L1_vs_Ns | +0.000 | [-0.010, +0.010] | 0.951 | 1.000 | no |
| Ns_vs_P | -0.000 | [-0.010, +0.010] | 0.951 | 1.000 | no |
| Nv_vs_P | +0.039 | [+0.026, +0.053] | 0.000 | 0.000 | **yes** |

**Interpretation**

- **L2 vs P**: significant: higher by 0.024 (95% CI [+0.014, +0.035], Holm p=0.000).
- **L2 vs best-of-N (verifier-select), compute-matched**: significant: lower by 0.015 (95% CI [-0.025, -0.005], Holm p=0.006). Best-of-N is significantly better at equal compute — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff +0.000, Holm p=1.000, n=300).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff +0.000, Holm p=1.000, n=300).
- **best-of-N (self/majority) vs P**: no significant difference (diff -0.000, Holm p=1.000, n=300).
- **best-of-N (verifier-select) vs P**: significant: higher by 0.039 (95% CI [+0.026, +0.053], Holm p=0.000).
- **Most cost-efficient (pass per 1k tokens)**: P (1.750); ranking P 1.750, L2 1.011, N_v@2 0.912, N_s@2 0.874, L1 0.820.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.80 | 0.885 | yes |
| L1 | 0.79 | 0.885 | yes |
| L2 | 0.88 | 0.909 | yes |
| N_v@2 | 0.93 | 0.924 | yes |
| N_s@2 | 0.85 | 0.885 | yes |

L2 iterations-to-success: {'0': 1328, 'hit_cap': 136, '1': 29, '2': 6, '3': 1}; hit-cap rate 0.09; regression rate 0.00; verifier-pass-but-graded-fail 0.00.
L1 self-stop rate 1.00 (declined to revise 1.00); regression rate 0.00.

![acc gsm8k|qwen2.5:7b](reports/fig_acc_gsm8k_qwen2.5_7b.png)
![budget gsm8k|qwen2.5:7b](reports/fig_budget_gsm8k_qwen2.5_7b.png)
![iters gsm8k|qwen2.5:7b](reports/fig_iters_gsm8k_qwen2.5_7b.png)
![cost gsm8k|qwen2.5:7b](reports/fig_cost_gsm8k_qwen2.5_7b.png)

## humaneval — qwen2.5-coder:7b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 0.862 | [0.852, 0.872] | 377 | 2.285 |
| L1 | 0.862 | [0.852, 0.872] | 827 | 1.042 |
| L2 | 0.887 | [0.870, 0.904] | 932 | 0.953 |
| N_v@2 | 0.909 | [0.892, 0.926] | 757 | 1.202 |
| N_s@2 | 0.877 | [0.868, 0.886] | 1187 | 0.739 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=2 (≈ L2's tokens; L2 averaged 1.50 calls/item), N_s=2 (≈ L1's tokens; L1 averaged 2.00). Rounding L2's mean call count instead would pin N_v to 1 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.025 | [+0.009, +0.044] | 0.001 | 0.005 | **yes** |
| L1_vs_P | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 | no |
| L2_vs_Nv | -0.022 | [-0.041, -0.003] | 0.025 | 0.101 | no |
| L1_vs_Ns | -0.015 | [-0.033, +0.003] | 0.099 | 0.298 | no |
| Ns_vs_P | +0.015 | [-0.003, +0.033] | 0.099 | 0.298 | no |
| Nv_vs_P | +0.047 | [+0.029, +0.067] | 0.000 | 0.000 | **yes** |

**Interpretation**

- **L2 vs P**: significant: higher by 0.025 (95% CI [+0.009, +0.044], Holm p=0.005).
- **L2 vs best-of-N (verifier-select), compute-matched**: no significant difference (diff -0.022, Holm p=0.101, n=158). Not distinguishable from best-of-N — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff +0.000, Holm p=1.000, n=158).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff -0.015, Holm p=0.298, n=158).
- **best-of-N (self/majority) vs P**: no significant difference (diff +0.015, Holm p=0.298, n=158).
- **best-of-N (verifier-select) vs P**: significant: higher by 0.047 (95% CI [+0.029, +0.067], Holm p=0.000).
- **Most cost-efficient (pass per 1k tokens)**: P (2.285); ranking P 2.285, N_v@2 1.202, L1 1.042, L2 0.953, N_s@2 0.739.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.68 | 0.862 | no |
| L1 | 0.69 | 0.862 | no |
| L2 | 0.76 | 0.887 | no |
| N_v@2 | 0.78 | 0.909 | no |
| N_s@2 | 0.73 | 0.877 | no |

L2 iterations-to-success: {'0': 639, 'hit_cap': 117, '2': 5, '1': 28, '3': 1}; hit-cap rate 0.15; regression rate 0.01; verifier-pass-but-graded-fail 0.02.
L1 self-stop rate 1.00 (declined to revise 1.00); regression rate 0.00.

![acc humaneval|qwen2.5-coder:7b](reports/fig_acc_humaneval_qwen2.5-coder_7b.png)
![budget humaneval|qwen2.5-coder:7b](reports/fig_budget_humaneval_qwen2.5-coder_7b.png)
![iters humaneval|qwen2.5-coder:7b](reports/fig_iters_humaneval_qwen2.5-coder_7b.png)
![cost humaneval|qwen2.5-coder:7b](reports/fig_cost_humaneval_qwen2.5-coder_7b.png)

## humaneval — qwen2.5:3b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 0.719 | [0.674, 0.764] | 356 | 2.018 |
| L1 | 0.713 | [0.665, 0.760] | 1525 | 0.467 |
| L2 | 0.751 | [0.723, 0.778] | 1528 | 0.491 |
| N_v@4 | 0.837 | [0.823, 0.851] | 1425 | 0.588 |
| N_s@3 | 0.716 | [0.670, 0.763] | 1581 | 0.453 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=4 (≈ L2's tokens; L2 averaged 2.01 calls/item), N_s=3 (≈ L1's tokens; L1 averaged 3.07). Rounding L2's mean call count instead would pin N_v to 2 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.032 | [+0.010, +0.056] | 0.006 | 0.023 | **yes** |
| L1_vs_P | -0.006 | [-0.020, +0.008] | 0.375 | 1.000 | no |
| L2_vs_Nv | -0.087 | [-0.114, -0.060] | 0.000 | 0.000 | **yes** |
| L1_vs_Ns | -0.004 | [-0.019, +0.011] | 0.641 | 1.000 | no |
| Ns_vs_P | -0.003 | [-0.010, +0.004] | 0.572 | 1.000 | no |
| Nv_vs_P | +0.118 | [+0.091, +0.147] | 0.000 | 0.000 | **yes** |

**Interpretation**

- **L2 vs P**: significant: higher by 0.032 (95% CI [+0.010, +0.056], Holm p=0.023).
- **L2 vs best-of-N (verifier-select), compute-matched**: significant: lower by 0.087 (95% CI [-0.114, -0.060], Holm p=0.000). Best-of-N is significantly better at equal compute — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff -0.006, Holm p=1.000, n=158).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff -0.004, Holm p=1.000, n=158).
- **best-of-N (self/majority) vs P**: no significant difference (diff -0.003, Holm p=1.000, n=158).
- **best-of-N (verifier-select) vs P**: significant: higher by 0.118 (95% CI [+0.091, +0.147], Holm p=0.000).
- **Most cost-efficient (pass per 1k tokens)**: P (2.018); ranking P 2.018, N_v@4 0.588, L2 0.491, L1 0.467, N_s@3 0.453.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.55 | 0.719 | no |
| L1 | 0.53 | 0.713 | no |
| L2 | 0.67 | 0.751 | yes |
| N_v@4 | 0.68 | 0.837 | no |
| N_s@3 | 0.58 | 0.716 | no |

L2 iterations-to-success: {'0': 501, 'hit_cap': 248, '2': 10, '1': 28, '3': 3}; hit-cap rate 0.31; regression rate 0.01; verifier-pass-but-graded-fail 0.01.
L1 self-stop rate 0.65 (declined to revise 0.64); regression rate 0.02.

![acc humaneval|qwen2.5:3b](reports/fig_acc_humaneval_qwen2.5_3b.png)
![budget humaneval|qwen2.5:3b](reports/fig_budget_humaneval_qwen2.5_3b.png)
![iters humaneval|qwen2.5:3b](reports/fig_iters_humaneval_qwen2.5_3b.png)
![cost humaneval|qwen2.5:3b](reports/fig_cost_humaneval_qwen2.5_3b.png)

## humaneval — qwen2.5:7b

| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |
|---|---|---|---|---|
| P | 0.862 | [0.831, 0.893] | 363 | 2.376 |
| L1 | 0.858 | [0.830, 0.886] | 821 | 1.045 |
| L2 | 0.894 | [0.873, 0.914] | 925 | 0.967 |
| N_v@3 | 0.913 | [0.908, 0.917] | 1087 | 0.840 |
| N_s@2 | 0.878 | [0.864, 0.893] | 1140 | 0.770 |

Compute match (by tokens, the true compute unit): best-of-N is read off the budget curve at the n whose token cost ≈ the loop's. N_v=3 (≈ L2's tokens; L2 averaged 1.53 calls/item), N_s=2 (≈ L1's tokens; L1 averaged 2.02). Rounding L2's mean call count instead would pin N_v to 2 — but the loop's call count is bimodal (most items solved in one call, some hit the cap), so that undercounts best-of-N; the full budget curve figure shows every n.

| comparison | diff | 95% CI | p | Holm p | significant |
|---|---|---|---|---|---|
| L2_vs_P | +0.032 | [+0.015, +0.049] | 0.000 | 0.000 | **yes** |
| L1_vs_P | -0.004 | [-0.009, +0.000] | 0.089 | 0.156 | no |
| L2_vs_Nv | -0.019 | [-0.039, +0.001] | 0.058 | 0.156 | no |
| L1_vs_Ns | -0.020 | [-0.037, -0.004] | 0.018 | 0.072 | no |
| Ns_vs_P | +0.016 | [-0.000, +0.032] | 0.052 | 0.156 | no |
| Nv_vs_P | +0.051 | [+0.032, +0.071] | 0.000 | 0.000 | **yes** |

**Interpretation**

- **L2 vs P**: significant: higher by 0.032 (95% CI [+0.015, +0.049], Holm p=0.000).
- **L2 vs best-of-N (verifier-select), compute-matched**: no significant difference (diff -0.019, Holm p=0.156, n=158). Not distinguishable from best-of-N — the loop's gain over P is verification + retries, not refinement.
- **L1 vs P**: no significant difference (diff -0.004, Holm p=0.156, n=158).
- **L1 vs best-of-N (self/majority), compute-matched**: no significant difference (diff -0.020, Holm p=0.072, n=158).
- **best-of-N (self/majority) vs P**: no significant difference (diff +0.016, Holm p=0.156, n=158).
- **best-of-N (verifier-select) vs P**: significant: higher by 0.051 (95% CI [+0.032, +0.071], Holm p=0.000).
- **Most cost-efficient (pass per 1k tokens)**: P (2.376); ranking P 2.376, L1 1.045, L2 0.967, N_v@3 0.840, N_s@2 0.770.

**Pre-registered prediction vs observed**

| strategy | predicted | observed | within band? |
|---|---|---|---|
| P | 0.68 | 0.862 | no |
| L1 | 0.69 | 0.858 | no |
| L2 | 0.76 | 0.894 | no |
| N_v@3 | 0.78 | 0.913 | no |
| N_s@2 | 0.73 | 0.878 | no |

L2 iterations-to-success: {'0': 626, 'hit_cap': 113, '1': 31, '2': 14, '3': 6}; hit-cap rate 0.14; regression rate 0.01; verifier-pass-but-graded-fail 0.02.
L1 self-stop rate 1.00 (declined to revise 0.99); regression rate 0.00.

![acc humaneval|qwen2.5:7b](reports/fig_acc_humaneval_qwen2.5_7b.png)
![budget humaneval|qwen2.5:7b](reports/fig_budget_humaneval_qwen2.5_7b.png)
![iters humaneval|qwen2.5:7b](reports/fig_iters_humaneval_qwen2.5_7b.png)
![cost humaneval|qwen2.5:7b](reports/fig_cost_humaneval_qwen2.5_7b.png)

## Crux predictions vs observed

| crux | predicted | 
|---|---|
| L2_vs_Nv | not significant (refine ~ resample) |
| L1_vs_Ns | N_s > L1 |
| L1_vs_P | ~0 or slight harm from L1 |
| Ns_vs_P | small + (large + and significant on gsm8k) |
| L2_vs_P | L2 > P (significant) where a real verifier exists |
| Nv_vs_P | N_v > P (significant) |

See each cell's comparison table for the observed verdict.


## Threats to validity

Carried over from DESIGN.md; the ones that bite hardest here:

- **GSM8K L2/N_v are an oracle upper bound**, not deployable (the checker uses the gold answer).
- **Code is graded on held-out tests** the loop never saw; the verifier-pass-but-graded-fail rate quantifies overfitting to the loop's tests.
- **Compute is matched on model calls, not tokens.** Loop calls accumulate context and cost more tokens each, so call-matching is generous to the loop; the pass-per-1k-tokens column is the cost-fair view.
- **Small local models** (qwen2.5 3b/7b) may not represent frontier refinement quality; treat the 3b->7b trend as the only in-study scaling signal.
- **Benchmark contamination** likely inflates absolute numbers but affects all conditions equally, so relative comparisons hold.
- **Few seeds** widen CIs; a null is reported as 'no significant difference', not 'equal'.
