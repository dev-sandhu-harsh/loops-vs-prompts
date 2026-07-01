import argparse
import json
import os
from collections import defaultdict

from lvp import config
from lvp.aggregate import load_outcomes

# Subjective categories are labeled by hand; objective ones are auto-suggested below.
RUBRIC = ["wrong_approach", "arithmetic_logic_slip", "format_error", "gave_up_refused",
          "verifier_false_negative", "timeout_crash", "regression"]


def auto_category(o):
    if o.get("errored"):
        return "timeout_crash"
    if o.get("verifier_passed_but_graded_fail"):
        return "verifier_false_negative"
    if o.get("parse_failed"):
        return "format_error"
    if o.get("regressed"):
        return "regression"
    return ""  # left for manual labeling


def load_final_completions(runs_dir, tag):
    """Map (task, model, strategy, seed, item_id) -> last completion text."""
    final = {}
    last_iter = {}
    if not os.path.isdir(runs_dir):
        return final
    for name in sorted(os.listdir(runs_dir)):
        if tag and tag not in name:
            continue
        path = os.path.join(runs_dir, name, "calls.jsonl")
        if not os.path.exists(path):
            continue
        with open(path) as fh:
            for line in fh:
                c = json.loads(line)
                if c["role"] not in ("gen", "revise"):
                    continue
                key = (c["task"], c["model"], c["strategy"], c["exp_seed"], c["item_id"])
                rank = (c.get("iter_index", 0), c.get("sample_index", 0))
                if key not in last_iter or rank > last_iter[key]:
                    last_iter[key] = rank
                    final[key] = c["completion"]
    return final


def main():
    ap = argparse.ArgumentParser(description="Failure taxonomy and labeling export.")
    ap.add_argument("--runs-dir", default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--sample-n", type=int, default=None)
    ap.add_argument("--config", default=None)
    args = ap.parse_args()

    cfg = config.load(args.config)
    runs_dir = args.runs_dir or config.abspath(cfg, "runs_dir")
    out_dir = args.out or config.abspath(cfg, "reports_dir")
    sample_n = args.sample_n or cfg["failure_analysis"]["sample_n"]
    os.makedirs(out_dir, exist_ok=True)

    rows = load_outcomes(runs_dir, args.tag)
    completions = load_final_completions(runs_dir, args.tag)

    auto = defaultdict(lambda: defaultdict(int))   # (task,model,strategy) -> category -> count
    failures = defaultdict(int)
    sample = []
    seen = defaultdict(int)

    for o in rows:
        if o["strategy"] == "N":
            continue  # best-of-N failure modes are summarized via per-sample data, not here
        cell = (o["task"], o["model"], o["strategy"])
        if o.get("passed"):
            continue
        failures[cell] += 1
        cat = auto_category(o)
        auto[cell][cat or "needs_manual_label"] += 1
        if o["exp_seed"] == min(x["exp_seed"] for x in rows) and seen[cell] < sample_n:
            seen[cell] += 1
            key = (o["task"], o["model"], o["strategy"], o["exp_seed"], o["item_id"])
            sample.append({"task": o["task"], "model": o["model"], "strategy": o["strategy"],
                           "item_id": o["item_id"], "auto_category": cat,
                           "manual_label": "", "rubric": RUBRIC,
                           "final_completion": completions.get(key, "")[:2000]})

    lines = ["# Failure analysis\n",
             "Automatic categories are computed for all failures. Subjective categories "
             "(wrong_approach vs arithmetic_logic_slip) are left blank in the sample export "
             "for manual labeling against the rubric. No LLM judge is used.\n"]
    for cell in sorted(auto):
        task, model, strat = cell
        lines.append(f"\n## {task} | {model} | {strat}  (failures: {failures[cell]})")
        for cat, n in sorted(auto[cell].items(), key=lambda kv: -kv[1]):
            lines.append(f"- {cat}: {n}")
    with open(os.path.join(out_dir, "failure_analysis.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out_dir, "failure_sample.jsonl"), "w") as fh:
        for s in sample:
            fh.write(json.dumps(s) + "\n")
    print(f"wrote failure_analysis.md and failure_sample.jsonl ({len(sample)} items) to {out_dir}")


if __name__ == "__main__":
    main()
