# Prompt tuning (dev only)

Model: qwen2.5:3b, greedy (temp 0). Dev sets: MBPP (code), GSM8K-train (math), fresh synthetic seed 999 (extraction). Test sets untouched. Winner = highest dev pass rate (ties: fewer parse failures, then keep current).


## gsm8k (dev n=50)

| candidate | dev pass | parse-fail |
|---|---|---|
| A_current | 0.960 | 0.000 |
| B_zeroshot | 0.920 | 0.000 |
| C_verify | 0.920 | 0.000 |

Winner: **A_current** (dev pass 0.960).
 Current prompt retained.

## humaneval (dev n=25)

| candidate | dev pass | parse-fail |
|---|---|---|
| A_current | 0.640 | 0.000 |
| B_terse | 0.640 | 0.000 |
| C_edgecases | 0.600 | 0.000 |

Winner: **A_current** (dev pass 0.640).
 Current prompt retained.

## extraction (dev n=50)

| candidate | dev pass | parse-fail |
|---|---|---|
| A_current | 1.000 | 0.000 |
| B_strict | 0.900 | 0.000 |
| C_strict2 | 1.000 | 0.000 |

Winner: **A_current** (dev pass 1.000).
 Current prompt retained.
