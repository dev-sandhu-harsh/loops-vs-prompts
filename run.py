import argparse
import json
import os
import sys
import time

from lvp import config, logio, strategies
from lvp.ollama_client import model_digest
from lvp.strategies.base import Ctx
from lvp.tasks import get_adapter


def main():
    sys.stdout.reconfigure(line_buffering=True)  # flush progress per line when redirected to a file
    ap = argparse.ArgumentParser(description="Run one strategy x task x model x seed cell.")
    ap.add_argument("--strategy", required=True, choices=["P", "L1", "L2", "N"])
    ap.add_argument("--task", required=True, choices=["humaneval", "gsm8k", "extraction"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--temp", type=float, default=None, help="override decoding temperature")
    ap.add_argument("--limit", type=int, default=None, help="first N items only (dry runs)")
    ap.add_argument("--config", default=None)
    ap.add_argument("--tag", default="", help="suffix appended to the run id")
    ap.add_argument("--run-id", default=None, help="deterministic run id (enables resume)")
    ap.add_argument("--runs-dir", default=None, help="override output directory for runs")
    args = ap.parse_args()

    cfg = config.load(args.config)
    adapter = get_adapter(args.task, cfg)
    module = strategies.get(args.strategy)

    temperature = args.temp if args.temp is not None else cfg["decoding"]["temperature"]
    run_id = args.run_id or (logio.make_run_id(args.strategy, args.task, args.model, args.seed)
                             + (args.tag and f"_{args.tag}"))
    runs_root = args.runs_dir or config.abspath(cfg, "runs_dir")
    run_dir = os.path.join(runs_root, run_id)
    logger = logio.RunLogger(run_dir)
    base_url = cfg["ollama"]["base_url"]
    env = logio.snapshot_env(run_dir, cfg, args.model, base_url)
    digest = env.get("model_digest", "")

    items = adapter.items()
    if args.limit:
        items = items[:args.limit]
    with open(os.path.join(run_dir, "items.json"), "w") as fh:
        json.dump({"item_ids": [adapter.item_id(p) for p in items],
                   "dropped_ids": adapter.dropped_ids()}, fh, indent=2)

    ctx = Ctx(run_id=run_id, task=args.task, model=args.model, exp_seed=args.seed,
              temperature=temperature, cfg=cfg, adapter=adapter, logger=logger)
    ctx._strategy = args.strategy

    print(f"[{run_id}] {len(items)} items, strategy={args.strategy} temp={temperature}")
    passed = 0
    t0 = time.perf_counter()
    for i, problem in enumerate(items, 1):
        outcome = module.run_item(ctx, problem)
        outcome.update({"run_id": run_id, "ts": time.time(), "task": args.task,
                        "model": args.model, "model_digest": digest, "exp_seed": args.seed,
                        "temperature": temperature})
        logger.log_outcome(outcome)
        passed += int(outcome.get("passed", False))
        if i % 10 == 0 or i == len(items):
            rate = passed / i
            elapsed = time.perf_counter() - t0
            print(f"  {i}/{len(items)}  pass~{rate:.2f}  {elapsed/i:.1f}s/item")

    logger.close()
    with open(os.path.join(run_dir, "done.json"), "w") as fh:
        json.dump({"n_items": len(items), "passed_flag": passed}, fh)
    print(f"[{run_id}] done. raw pass flag={passed}/{len(items)}. dir={run_dir}")


if __name__ == "__main__":
    main()
