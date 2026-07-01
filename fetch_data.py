import argparse
import os
import urllib.request

from lvp import config

SOURCES = {
    "HumanEval.jsonl.gz":
        "https://github.com/openai/human-eval/raw/master/data/HumanEval.jsonl.gz",
    "gsm8k_test.jsonl":
        "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl",
    "gsm8k_train.jsonl":
        "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/train.jsonl",
    # Optional dev set for tuning code prompts (kept disjoint from the HumanEval test set).
    "mbpp_sanitized.json":
        "https://raw.githubusercontent.com/google-research/google-research/master/mbpp/sanitized-mbpp.json",
}


def main():
    ap = argparse.ArgumentParser(description="Download benchmark data into the data directory.")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = config.load()
    data_dir = config.abspath(cfg, "data_dir")
    os.makedirs(data_dir, exist_ok=True)

    for name, url in SOURCES.items():
        dest = os.path.join(data_dir, name)
        if os.path.exists(dest) and not args.force:
            print(f"skip {name} (exists)")
            continue
        print(f"fetch {name} <- {url}")
        urllib.request.urlretrieve(url, dest)
        print(f"  {os.path.getsize(dest)} bytes")


if __name__ == "__main__":
    main()
