import json
import os
import platform
import subprocess
import sys
import time

from . import ollama_client


def make_run_id(strategy, task, model, seed):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    safe_model = model.replace(":", "_").replace("/", "_")
    return f"{stamp}_{task}_{safe_model}_{strategy}_s{seed}"


class RunLogger:
    """Append-only JSONL writers for per-call and per-item records."""

    def __init__(self, run_dir):
        self.run_dir = run_dir
        os.makedirs(run_dir, exist_ok=True)
        self._calls = open(os.path.join(run_dir, "calls.jsonl"), "a")
        self._outcomes = open(os.path.join(run_dir, "outcomes.jsonl"), "a")

    def log_call(self, record):
        self._calls.write(json.dumps(record) + "\n")
        self._calls.flush()

    def log_outcome(self, record):
        self._outcomes.write(json.dumps(record) + "\n")
        self._outcomes.flush()

    def close(self):
        self._calls.close()
        self._outcomes.close()


def _pip_freeze():
    try:
        out = subprocess.run([sys.executable, "-m", "pip", "freeze"],
                             capture_output=True, text=True, timeout=60)
        return out.stdout.splitlines()
    except Exception as exc:  # noqa: BLE001 - snapshot is best-effort
        return [f"pip freeze failed: {exc}"]


def snapshot_env(run_dir, cfg, model, base_url):
    """Record everything needed to reproduce or audit the run."""
    env = {
        "python": sys.version,
        "platform": platform.platform(),
        "ollama_version": _safe(lambda: ollama_client.version(base_url)),
        "model": model,
        "model_digest": _safe(lambda: ollama_client.model_digest(base_url, model)),
        "pip_freeze": _pip_freeze(),
        "config": cfg,
    }
    with open(os.path.join(run_dir, "env.json"), "w") as fh:
        json.dump(env, fh, indent=2)
    return env


def _safe(fn):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        return f"unavailable: {exc}"
