from . import base


def run_item(ctx, problem):
    a = ctx.adapter
    iid = a.item_id(problem)
    ctx._item_id = iid
    pool = ctx.cfg["budgets"]["M"]
    acc = base.Accumulator()
    samples = []
    contents = []

    with base.Timer() as timer:
        for j in range(pool):
            res, dropped = base.generate(ctx, a.gen_messages(problem), "gen", j, 0,
                                         base.derive(ctx, iid, j, "gen", 0))
            acc.add(res, dropped)
            contents.append(res.content)
            v_pass, _, _ = a.loop_verify(res.content, problem) if res.ok else (False, "", "empty")
            samples.append({
                "grade": bool(a.grade(res.content, problem)) if res.ok else False,
                "loop_pass": bool(v_pass),
                "majority_key": a.majority_key(res.content, problem) if a.supports_majority and res.ok else None,
                "parse_failed": bool(a.parse_failed(res.content, problem)) if res.ok else True,
                "prompt_tokens": res.prompt_tokens, "completion_tokens": res.completion_tokens,
                "ok": res.ok,
            })

        # Self-select (no external signal) needs a model call. Majority-vote tasks do not.
        selector_by_n = {}
        if not a.supports_majority:
            for n in range(2, pool + 1):
                msgs = a.selector_messages(problem, contents[:n])
                sres, dropped = base.generate(ctx, msgs, "select", n, 0,
                                              base.derive(ctx, iid, n, "select", 0))
                acc.add(sres, dropped)
                idx = a.parse_selector_choice(sres.content, n) if sres.ok else 0
                selector_by_n[str(n)] = {"index": idx, "prompt_tokens": sres.prompt_tokens,
                                         "completion_tokens": sres.completion_tokens}

    return {"strategy": "N", "item_id": iid, "is_oracle": a.is_oracle,
            "supports_majority": a.supports_majority, "samples": samples,
            "selector_by_n": selector_by_n, "wall_ms": timer.wall_ms, **acc.totals(),
            "passed": any(s["grade"] for s in samples)}  # convenience flag; curves computed in aggregate
