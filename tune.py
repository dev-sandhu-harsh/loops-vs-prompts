"""Dev prompt-tuning. Evaluates candidate generation prompts on held-out dev sets
(MBPP for code, GSM8K-train for math, fresh synthetic for extraction), reports dev pass
rates, freezes the winner into prompts/, and writes TUNING.md. Test sets are never used."""
import argparse
import json
import os
import random

from lvp import config, prompts
from lvp.ollama_client import chat
from lvp.tasks import gsm8k, humaneval, extraction
from lvp.verifiers import code_tests, gsm8k_checker, schema_validator

DEV_MODEL = "qwen2.5:3b"   # tune on the smaller model; format compliance there transfers up
DEV_SIZES = {"humaneval": 25, "gsm8k": 50, "extraction": 50}


def _opts(cfg):
    d = cfg["decoding"]
    return {"temperature": 0.0, "top_p": d["top_p"], "top_k": d["top_k"],
            "num_ctx": d["num_ctx"], "seed": 0}


def _call(cfg, system, user):
    o = cfg["ollama"]
    res = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
               DEV_MODEL, _opts(cfg), o["base_url"], o["request_timeout_s"])
    return res.content if res.ok else ""


def mbpp_dev(cfg, n):
    path = os.path.join(config.abspath(cfg, "data_dir"), "mbpp_sanitized.json")
    with open(path) as fh:
        rows = json.load(fh)
    rows = random.Random(7).sample(rows, n)
    items = []
    for r in rows:
        tests = r["test_list"]
        desc = r["prompt"] + "\n\nYour function must satisfy:\n" + "\n".join(tests[:2])
        items.append({"prompt_text": desc, "tests": tests,
                      "imports": r.get("test_imports", [])})
    return items


def grade_code(content, it):
    code = humaneval.extract_code(content, "", "")
    if not code.strip():
        return 0, 1
    source = code + "\n" + "\n".join(it["imports"]) + "\n" + "\n".join(it["tests"]) + "\n"
    return int(code_tests.run_raw(source).passed), 0


def grade_math(content, it):
    res = gsm8k_checker.check(content, it["gold"])
    return int(res.correct), int(res.parse_failed)


def grade_extract(content, it):
    _, obj = schema_validator.validate(content, it["schema"])
    pf = int(schema_validator.extract_json(content) is None)
    return int(extraction.records_match(obj, it["gold"])), pf


def evaluate(cfg, system, template, build_user, grade, items):
    passed = parsefail = 0
    for it in items:
        content = _call(cfg, system, prompts.render(template, **build_user(it)))
        ok, pf = grade(content, it)
        passed += ok
        parsefail += pf
    n = len(items)
    return passed / n, parsefail / n


TASKS = {
    "gsm8k": {
        "system": gsm8k.SYSTEM,
        "build_user": lambda it: {"QUESTION": it["question"]},
        "grade": grade_math,
    },
    "humaneval": {
        "system": humaneval.SYSTEM,
        "build_user": lambda it: {"PROMPT": it["prompt_text"]},
        "grade": grade_code,
    },
    "extraction": {
        "system": extraction.SYSTEM,
        "build_user": lambda it: {"SCHEMA": json.dumps(it["schema"], indent=2),
                                  "DOCUMENT": it["document"]},
        "grade": grade_extract,
    },
}


def candidates(task, current):
    if task == "gsm8k":
        return {
            "A_current": current,
            "B_zeroshot": ("Solve the math word problem step by step, then put the final "
                           "answer on the last line as exactly:\nAnswer: <number>\n\n"
                           "Problem: <<QUESTION>>\nSolution:"),
            "C_verify": current + "\n\nBefore the final line, re-check your arithmetic.",
        }
    if task == "humaneval":
        return {
            "A_current": current,
            "B_terse": ("Write the complete Python function for the task below. Respond "
                        "with exactly one ```python code block containing the full function "
                        "and any imports it needs, and nothing else.\n\n<<PROMPT>>"),
            "C_edgecases": ("Implement the function below. First consider edge cases "
                            "(empty input, boundaries, types), then output the complete "
                            "function in a single ```python block and nothing after it.\n\n<<PROMPT>>"),
        }
    return {
        "A_current": current,
        "B_strict": ("Extract the fields into one JSON object matching the schema. Output "
                     "only the JSON, no markdown. Map currency symbols $/EUR/GBP signs to the "
                     "codes USD/EUR/GBP; map Paid/Unpaid to true/false.\n\nSchema:\n<<SCHEMA>>\n\n"
                     "Document:\n<<DOCUMENT>>"),
        "C_strict2": ("Read the document and return a single JSON object conforming exactly "
                      "to the schema (correct types, required keys, valid enums). Output only "
                      "the JSON object.\n\nSchema:\n<<SCHEMA>>\n\nDocument:\n<<DOCUMENT>>"),
    }


def dev_items(cfg, task):
    n = DEV_SIZES[task]
    if task == "gsm8k":
        rows = random.Random(20).sample(gsm8k.load_split(config.abspath(cfg, "data_dir"), "train"), n)
        return [{"question": r["question"], "gold": gsm8k.gold_of(r)} for r in rows]
    if task == "humaneval":
        return mbpp_dev(cfg, n)
    return extraction.generate(n, seed=999)   # disjoint from the test generator seed


def main():
    ap = argparse.ArgumentParser(description="Tune generation prompts on dev sets.")
    ap.add_argument("--tasks", nargs="*", default=["gsm8k", "humaneval", "extraction"])
    ap.add_argument("--config", default=None)
    ap.add_argument("--apply", action="store_true", help="overwrite prompts/ with winners")
    args = ap.parse_args()

    cfg = config.load(args.config)
    prompts_dir = config.abspath(cfg, "prompts_dir")
    report = ["# Prompt tuning (dev only)\n",
              f"Model: {DEV_MODEL}, greedy (temp 0). Dev sets: MBPP (code), GSM8K-train "
              "(math), fresh synthetic seed 999 (extraction). Test sets untouched. "
              "Winner = highest dev pass rate (ties: fewer parse failures, then keep current).\n"]

    for task in args.tasks:
        spec = TASKS[task]
        current = prompts.load(prompts_dir, f"{task}_gen")
        items = dev_items(cfg, task)
        report.append(f"\n## {task} (dev n={len(items)})\n")
        report.append("| candidate | dev pass | parse-fail |")
        report.append("|---|---|---|")
        scored = {}
        for name, template in candidates(task, current).items():
            pr, pf = evaluate(cfg, spec["system"], template, spec["build_user"], spec["grade"], items)
            scored[name] = (pr, pf, template)
            report.append(f"| {name} | {pr:.3f} | {pf:.3f} |")
            print(f"{task} {name}: pass={pr:.3f} parsefail={pf:.3f}")
        winner = max(scored, key=lambda k: (round(scored[k][0], 3), -round(scored[k][1], 3),
                                            k == "A_current"))
        report.append(f"\nWinner: **{winner}** (dev pass {scored[winner][0]:.3f}).")
        if args.apply and winner != "A_current":
            with open(os.path.join(prompts_dir, f"{task}_gen.txt"), "w") as fh:
                fh.write(scored[winner][2].rstrip("\n") + "\n")
            report.append(" Applied to prompts/.")
        elif winner != "A_current":
            report.append(" (run with --apply to freeze it)")
        else:
            report.append(" Current prompt retained.")

    with open("TUNING.md", "w") as fh:
        fh.write("\n".join(report) + "\n")
    print("wrote TUNING.md")


if __name__ == "__main__":
    main()
