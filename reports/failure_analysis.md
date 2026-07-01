# Failure analysis

Automatic categories are computed for all failures. Subjective categories (wrong_approach vs arithmetic_logic_slip) are left blank in the sample export for manual labeling against the rubric. No LLM judge is used.


## extraction | qwen2.5:3b | L1  (failures: 1)
- needs_manual_label: 1

## extraction | qwen2.5:3b | L2  (failures: 1)
- verifier_false_negative: 1

## extraction | qwen2.5:3b | P  (failures: 1)
- needs_manual_label: 1

## gsm8k | qwen2.5:3b | L1  (failures: 280)
- needs_manual_label: 278
- regression: 1
- timeout_crash: 1

## gsm8k | qwen2.5:3b | L2  (failures: 224)
- needs_manual_label: 222
- timeout_crash: 2

## gsm8k | qwen2.5:3b | P  (failures: 279)
- needs_manual_label: 278
- timeout_crash: 1

## gsm8k | qwen2.5:7b | L1  (failures: 172)
- needs_manual_label: 172

## gsm8k | qwen2.5:7b | L2  (failures: 136)
- needs_manual_label: 136

## gsm8k | qwen2.5:7b | P  (failures: 172)
- needs_manual_label: 172

## humaneval | qwen2.5-coder:7b | L1  (failures: 109)
- needs_manual_label: 109

## humaneval | qwen2.5-coder:7b | L2  (failures: 89)
- needs_manual_label: 68
- verifier_false_negative: 17
- regression: 4

## humaneval | qwen2.5-coder:7b | P  (failures: 109)
- needs_manual_label: 109

## humaneval | qwen2.5:3b | L1  (failures: 227)
- needs_manual_label: 209
- regression: 16
- timeout_crash: 1
- format_error: 1

## humaneval | qwen2.5:3b | L2  (failures: 197)
- needs_manual_label: 178
- regression: 10
- verifier_false_negative: 9

## humaneval | qwen2.5:3b | P  (failures: 222)
- needs_manual_label: 221
- format_error: 1

## humaneval | qwen2.5:7b | L1  (failures: 112)
- needs_manual_label: 109
- regression: 2
- format_error: 1

## humaneval | qwen2.5:7b | L2  (failures: 84)
- needs_manual_label: 64
- verifier_false_negative: 16
- regression: 3
- format_error: 1

## humaneval | qwen2.5:7b | P  (failures: 109)
- needs_manual_label: 109
