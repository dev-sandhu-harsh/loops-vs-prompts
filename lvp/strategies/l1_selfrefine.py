from . import base

STOP_MARKER = "NO ISSUES FOUND"


def run_item(ctx, problem):
    a = ctx.adapter
    iid = a.item_id(problem)
    ctx._item_id = iid
    k1 = ctx.cfg["budgets"]["K1"]
    acc = base.Accumulator()

    with base.Timer() as timer:
        messages = list(a.gen_messages(problem))
        seed = base.derive(ctx, iid, 0, "gen", 0)
        res, dropped = base.generate(ctx, messages, "gen", 0, 0, seed)
        acc.add(res, dropped)
        messages.append({"role": "assistant", "content": res.content})
        grade_initial = a.grade(res.content, problem) if res.ok else False
        current = res.content

        iters_done = 0
        self_stopped = False
        for r in range(1, k1 + 1):
            messages.append({"role": "user", "content": a.critique_user(problem)})
            cres, dropped = base.generate(ctx, messages, "critique", 0, r,
                                          base.derive(ctx, iid, 0, "critique", r))
            acc.add(cres, dropped)
            messages.append({"role": "assistant", "content": cres.content})
            if STOP_MARKER in cres.content.upper():
                self_stopped = True
                break

            messages.append({"role": "user", "content": a.l1_revise_user(problem)})
            rres, dropped = base.generate(ctx, messages, "revise", 0, r,
                                          base.derive(ctx, iid, 0, "revise", r))
            acc.add(rres, dropped)
            messages.append({"role": "assistant", "content": rres.content})
            current = rres.content
            iters_done = r

        final_grade = a.grade(current, problem) if not acc.errored else False
        parse_failed = a.parse_failed(current, problem)

    return {"strategy": "L1", "item_id": iid, "passed": bool(final_grade),
            "grade_initial": bool(grade_initial), "iters_done": iters_done,
            "self_stopped": self_stopped, "self_stopped_no_revision": self_stopped and iters_done == 0,
            "hit_cap": (iters_done == k1) and not self_stopped,
            "regressed": bool(grade_initial and not final_grade),
            "parse_failed": bool(parse_failed), "wall_ms": timer.wall_ms, **acc.totals()}
