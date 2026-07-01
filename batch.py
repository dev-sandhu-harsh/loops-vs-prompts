import argparse
import itertools
import os
import subprocess
import sys

from lvp import config


def _safe(model):
    return model.replace(":", "_").replace("/", "_")


def cells(cfg, models, tasks, strategies, seeds, include_optional=False):
    enabled_tasks = {t for t, spec in cfg["tasks"].items() if spec.get("enabled")}
    for entry in cfg["models"]:
        if models and entry["name"] not in models:
            continue
        if entry.get("optional") and not include_optional and not models:
            continue  # skip optional models (e.g. unpulled qwen2.5-coder:7b) unless asked
        for task in entry["tasks"]:
            if task not in enabled_tasks:
                continue
            if tasks and task not in tasks:
                continue
            for strat in strategies:
                for seed in seeds:
                    yield entry["name"], task, strat, seed


def main():
    sys.stdout.reconfigure(line_buffering=True)  # flush progress per line when redirected to a file
    ap = argparse.ArgumentParser(description="Run every strategy x task x model x seed cell.")
    ap.add_argument("--models", nargs="*", default=None)
    ap.add_argument("--tasks", nargs="*", default=None)
    ap.add_argument("--strategies", nargs="*", default=None)
    ap.add_argument("--seeds", nargs="*", type=int, default=None)
    ap.add_argument("--limit", type=int, default=None, help="first N items (dry runs)")
    ap.add_argument("--tag", default="", help="suffix on run ids and a run filter")
    ap.add_argument("--force", action="store_true", help="re-run completed cells")
    ap.add_argument("--include-optional", action="store_true",
                    help="include models marked optional in config (e.g. qwen2.5-coder:7b)")
    ap.add_argument("--runs-dir", default=None, help="override output directory for runs")
    ap.add_argument("--config", default=None)
    args = ap.parse_args()

    cfg = config.load(args.config)
    runs_dir = args.runs_dir or config.abspath(cfg, "runs_dir")
    strategies = args.strategies or cfg["strategies"]
    seeds = args.seeds or cfg["seeds"]["experiment_seeds"]

    plan = list(cells(cfg, args.models, args.tasks, strategies, seeds, args.include_optional))
    print(f"{len(plan)} cells planned")
    for i, (model, task, strat, seed) in enumerate(plan, 1):
        suffix = f"_{args.tag}" if args.tag else ""
        run_id = f"{task}__{_safe(model)}__{strat}__s{seed}{suffix}"
        done = os.path.join(runs_dir, run_id, "done.json")
        if os.path.exists(done) and not args.force:
            print(f"[{i}/{len(plan)}] skip {run_id} (done)")
            continue
        cmd = [sys.executable, "run.py", "--strategy", strat, "--task", task,
               "--model", model, "--seed", str(seed), "--run-id", run_id]
        if args.runs_dir:
            cmd += ["--runs-dir", args.runs_dir]
        if args.limit:
            cmd += ["--limit", str(args.limit)]
        print(f"[{i}/{len(plan)}] {run_id}")
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print(f"  cell failed (exit {result.returncode}); continuing")


if __name__ == "__main__":
    main()
