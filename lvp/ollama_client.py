import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from hashlib import sha256


# Native /api/chat is used instead of the OpenAI-compatible /v1 endpoint because it
# returns prompt_eval_count/eval_count directly and accepts the full options block
# (seed, top_k, num_ctx) the experiment pins.

# Identical prompts hit Ollama's prompt cache, which zeroes prompt_eval_count on repeat
# calls. To keep token accounting comparable across strategies, bill every identical
# prompt the full count seen the first (uncached) time it was evaluated.
_PROMPT_TOKEN_MEMO = {}


@dataclass
class ChatResult:
    content: str
    prompt_tokens: int          # billed, cache-corrected
    completion_tokens: int
    raw_prompt_tokens: int      # as reported by Ollama
    latency_ms: float
    ok: bool = True
    error: str = None
    cached_prompt: bool = False
    raw: dict = field(default_factory=dict)


def version(base_url):
    with urllib.request.urlopen(f"{base_url}/api/version", timeout=10) as resp:
        return json.loads(resp.read())["version"]


def model_digest(base_url, model):
    body = json.dumps({"model": model}).encode()
    req = urllib.request.Request(f"{base_url}/api/show", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read())
    return data.get("details", {}).get("digest") or data.get("digest") or ""


def chat(messages, model, options, base_url, timeout, max_retries=3, backoff=2.0):
    payload = {"model": model, "messages": messages, "stream": False, "options": options}
    body = json.dumps(payload).encode()
    key = sha256((model + "|" + json.dumps(messages, sort_keys=True)).encode()).hexdigest()

    last_err = None
    for attempt in range(max_retries):
        start = time.perf_counter()
        try:
            req = urllib.request.Request(f"{base_url}/api/chat", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read())
            latency_ms = (time.perf_counter() - start) * 1000.0
            content = data.get("message", {}).get("content", "")
            raw_prompt = int(data.get("prompt_eval_count", 0) or 0)
            completion = int(data.get("eval_count", 0) or 0)
            memo = _PROMPT_TOKEN_MEMO.get(key, 0)
            billed_prompt = max(raw_prompt, memo)
            if billed_prompt > memo:
                _PROMPT_TOKEN_MEMO[key] = billed_prompt
            return ChatResult(
                content=content,
                prompt_tokens=billed_prompt,
                completion_tokens=completion,
                raw_prompt_tokens=raw_prompt,
                latency_ms=latency_ms,
                cached_prompt=(raw_prompt < memo),
                raw={k: data.get(k) for k in ("total_duration", "eval_duration",
                                              "prompt_eval_duration", "done_reason")},
            )
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            last_err = str(exc)
            if attempt < max_retries - 1:
                time.sleep(backoff * (attempt + 1))

    return ChatResult(content="", prompt_tokens=0, completion_tokens=0,
                      raw_prompt_tokens=0, latency_ms=0.0, ok=False, error=last_err)
