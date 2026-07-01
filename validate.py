import json
import os
import sys

from lvp import config
from lvp.tasks import gsm8k, humaneval, extraction
from lvp.verifiers import code_tests, gsm8k_checker, schema_validator

PASS = "PASS"
FAIL = "FAIL"
INFO = "INFO"


def validate_humaneval(cfg):
    """Run every canonical solution through both test splits; record problems that fail."""
    print("\n== HumanEval split + sandbox validation ==")
    data_dir = config.abspath(cfg, "data_dir")
    seed = cfg["seeds"]["test_split_seed"]
    frac = cfg["seeds"]["held_out_fraction"]
    problems = humaneval.load_problems(data_dir)
    structural_drops, canonical_drops, kept = [], [], 0

    for prob in problems:
        tid = prob["task_id"]
        split = humaneval.split_asserts(prob["test"], humaneval.config_seed(seed, tid), frac)
        if split is None:
            structural_drops.append(tid)
            continue
        loop_src, held_src, _ = split
        code = prob["prompt"] + prob["canonical_solution"]
        ok_loop = code_tests.run_tests(code, "", prob["entry_point"], loop_src,
                                       cfg["budgets"]["exec_timeout_s"], cfg["budgets"]["exec_mem_mb"]).passed
        ok_held = code_tests.run_tests(code, "", prob["entry_point"], held_src,
                                       cfg["budgets"]["exec_timeout_s"], cfg["budgets"]["exec_mem_mb"]).passed
        if not (ok_loop and ok_held):
            canonical_drops.append(tid)
        else:
            kept += 1

    drops = sorted(set(structural_drops) | set(canonical_drops))
    with open(os.path.join(data_dir, "humaneval_extra_drops.json"), "w") as fh:
        json.dump(sorted(canonical_drops), fh, indent=2)

    print(f"  total={len(problems)} kept={kept} "
          f"structural_drops={len(structural_drops)} canonical_drops={len(canonical_drops)}")
    if canonical_drops:
        print(f"  canonical failures (excluded): {canonical_drops}")
    status = PASS if kept >= 150 else FAIL
    print(f"  [{status}] {kept} usable problems (>=150 required)")
    return status == PASS


def validate_gsm8k_checker():
    print("\n== GSM8K answer-checker validation ==")
    cases = [
        ("Answer: 3000", "3,000", True),
        ("Answer: 3,000", "3000", True),
        ("Answer: $3000", "3000", True),
        ("Answer: 3000.0", "3000", True),
        ("Answer: 3000.00", "3000", True),
        ("Answer: -5", "-5", True),
        ("Answer: 1/2", "0.5", True),
        ("The answer is 0.5", "1/2", True),
        ("Answer: 12 apples", "12", True),
        ("Answer: 72.", "72", True),
        ("Answer: 1,234,567", "1234567", True),
        ("Answer: 0", "0", True),
        ("Step: 5 + 3 = 8. Answer: 8", "8", True),
        ("blah blah Answer: 30000", "3000", False),
        ("Answer: 30", "3000", False),
        ("Answer: 3001", "3000", False),
        ("Step: 5 + 3 = 8. Answer: 9", "8", False),
        ("No number here", "3000", False),
        ("Answer: 1/3", "0.3333", False),
    ]
    false_pos, false_neg = [], []
    for text, gold, expected in cases:
        got = gsm8k_checker.check(text, gold).correct
        if got and not expected:
            false_pos.append((text, gold))
        if expected and not got:
            false_neg.append((text, gold))
    print(f"  cases={len(cases)} false_positives={len(false_pos)} false_negatives={len(false_neg)}")
    if false_pos:
        print(f"  FALSE POSITIVES: {false_pos}")
    if false_neg:
        print(f"  false negatives: {false_neg}")
    status = PASS if not false_pos and not false_neg else FAIL
    print(f"  [{status}] zero false positives required")
    return not false_pos  # false positives are disqualifying; false negatives are reported


def validate_sandbox(cfg):
    print("\n== Sandbox validation ==")
    t = cfg["budgets"]["exec_timeout_s"]
    ok = True

    r = code_tests.run_tests("def f():\n    return 2", "", "f", "def check(c):\n    assert c() == 2", t)
    print(f"  normal pass -> passed={r.passed} kind={r.error_kind}")
    ok &= r.passed

    r = code_tests.run_tests("def f():\n    return 3", "", "f", "def check(c):\n    assert c() == 2", t)
    print(f"  assertion fail -> passed={r.passed} kind={r.error_kind}")
    ok &= (not r.passed and r.error_kind == "assert")

    r = code_tests.run_tests("def f():\n    raise ValueError('boom')", "", "f", "def check(c):\n    c()", t)
    print(f"  exception -> passed={r.passed} kind={r.error_kind} feedback~{r.feedback[-40:]!r}")
    ok &= (not r.passed and "ValueError" in r.feedback)

    r = code_tests.run_tests("def f():\n    while True:\n        pass", "", "f",
                             "def check(c):\n    c()", timeout_s=3)
    print(f"  infinite loop -> passed={r.passed} kind={r.error_kind}")
    ok &= (not r.passed and r.error_kind == "timeout")

    r = code_tests.run_tests("def f():\n    x = [0] * (10**9)\n    return len(x)", "", "f",
                             "def check(c):\n    c()", timeout_s=8, mem_mb=256)
    contained = not r.passed
    print(f"  [{INFO}] memory guard (platform-dependent) -> contained={contained} kind={r.error_kind}")

    status = PASS if ok else FAIL
    print(f"  [{status}] timeout, crash capture, and normal execution required")
    return ok


def validate_extraction(cfg):
    print("\n== Extraction validator validation ==")
    items = extraction.generate(3, seed=1)
    prob = items[0]
    good = json.dumps(prob["gold"])
    res_good, _ = schema_validator.validate(good, prob["schema"])
    bad = json.dumps({k: v for k, v in prob["gold"].items() if k != "amount_due"})
    res_bad, _ = schema_validator.validate(bad, prob["schema"])
    print(f"  good record valid={res_good.valid}; missing-field record valid={res_bad.valid}")
    grade_good = extraction.records_match(prob["gold"], prob["gold"])
    status = PASS if res_good.valid and not res_bad.valid and grade_good else FAIL
    print(f"  [{status}] good validates, bad rejected, grader matches gold")
    return status == PASS


def main():
    cfg = config.load()
    results = {
        "humaneval": validate_humaneval(cfg),
        "gsm8k_checker": validate_gsm8k_checker(),
        "sandbox": validate_sandbox(cfg),
        "extraction": validate_extraction(cfg),
    }
    print("\n== Summary ==")
    for name, ok in results.items():
        print(f"  {name}: {'PASS' if ok else 'FAIL'}")
    if not all(results.values()):
        sys.exit(1)
    print("\nAll critical harness checks passed.")


if __name__ == "__main__":
    main()
