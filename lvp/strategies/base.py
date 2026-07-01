import time
from dataclasses import dataclass

from .. import context, seeding
from ..ollama_client import chat


@dataclass
class Ctx:
    run_id: str
    task: str
    model: str
    exp_seed: int
    temperature: float
    cfg: dict
    adapter: object
    logger: object


def _options(cfg, temperature, seed):
    d = cfg["decoding"]
    return {"temperature": temperature, "top_p": d["top_p"], "top_k": d["top_k"],
            "num_ctx": d["num_ctx"], "seed": seed}


def generate(ctx, messages, role, sample_index, iter_index, seed):
    """Issue one chat call, fitting context to the window, and log it."""
    msgs, dropped = context.fit(messages, ctx.cfg)
    o = ctx.cfg["ollama"]
    res = chat(msgs, ctx.model, _options(ctx.cfg, ctx.temperature, seed),
               o["base_url"], o["request_timeout_s"], o["max_retries"], o["retry_backoff_s"])
    ctx.logger.log_call({
        "run_id": ctx.run_id, "task": ctx.task, "model": ctx.model, "exp_seed": ctx.exp_seed,
        "item_id": ctx._item_id, "strategy": ctx._strategy, "role": role,
        "sample_index": sample_index, "iter_index": iter_index, "seed": seed,
        "temperature": ctx.temperature, "prompt_tokens": res.prompt_tokens,
        "completion_tokens": res.completion_tokens, "raw_prompt_tokens": res.raw_prompt_tokens,
        "cached_prompt": res.cached_prompt, "latency_ms": round(res.latency_ms, 1),
        "ok": res.ok, "error": res.error, "truncated_rounds": dropped,
        "prompt_messages": msgs, "completion": res.content,
    })
    return res, dropped


def derive(ctx, item_id, sample_index, role, iter_index):
    return seeding.derive_seed(ctx.exp_seed, item_id, sample_index, role, iter_index)


class Accumulator:
    """Sums token use and call counts over the calls a strategy makes for one item."""

    def __init__(self):
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.errored = False
        self.truncated_rounds = 0

    def add(self, res, dropped=0):
        self.calls += 1
        self.prompt_tokens += res.prompt_tokens
        self.completion_tokens += res.completion_tokens
        self.truncated_rounds += dropped
        if not res.ok:
            self.errored = True
        return res

    def totals(self):
        return {
            "n_calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
            "errored": self.errored,
            "truncated_rounds": self.truncated_rounds,
        }


class Timer:
    def __enter__(self):
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.wall_ms = round((time.perf_counter() - self._t0) * 1000.0, 1)
