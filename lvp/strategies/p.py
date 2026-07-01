from . import base


def run_item(ctx, problem):
    a = ctx.adapter
    iid = a.item_id(problem)
    ctx._item_id = iid
    acc = base.Accumulator()
    with base.Timer() as timer:
        seed = base.derive(ctx, iid, 0, "gen", 0)
        res, dropped = base.generate(ctx, a.gen_messages(problem), "gen", 0, 0, seed)
        acc.add(res, dropped)
        passed = a.grade(res.content, problem) if res.ok else False
        parse_failed = a.parse_failed(res.content, problem) if res.ok else True
    return {"strategy": "P", "item_id": iid, "passed": bool(passed),
            "parse_failed": bool(parse_failed), "wall_ms": timer.wall_ms, **acc.totals()}
