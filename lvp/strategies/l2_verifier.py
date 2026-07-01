from . import base


def run_item(ctx, problem):
    a = ctx.adapter
    iid = a.item_id(problem)
    ctx._item_id = iid
    k2 = ctx.cfg["budgets"]["K2"]
    acc = base.Accumulator()
    feedback_log = []

    with base.Timer() as timer:
        messages = list(a.gen_messages(problem))
        res, dropped = base.generate(ctx, messages, "gen", 0, 0, base.derive(ctx, iid, 0, "gen", 0))
        acc.add(res, dropped)
        messages.append({"role": "assistant", "content": res.content})
        grade_initial = a.grade(res.content, problem) if res.ok else False
        current = res.content

        v_pass, feedback, kind = a.loop_verify(res.content, problem)
        verifier_passed = v_pass
        iters_to_success = 0 if v_pass else None
        iters_done = 0

        if not v_pass:
            for r in range(1, k2 + 1):
                feedback_log.append({"iter": r, "kind": kind, "feedback": feedback})
                messages.append({"role": "user", "content": a.l2_revise_user(problem, feedback)})
                rres, dropped = base.generate(ctx, messages, "revise", 0, r,
                                              base.derive(ctx, iid, 0, "revise", r))
                acc.add(rres, dropped)
                messages.append({"role": "assistant", "content": rres.content})
                current = rres.content
                iters_done = r
                v_pass, feedback, kind = a.loop_verify(current, problem)
                if v_pass:
                    verifier_passed = True
                    iters_to_success = r
                    break

        final_grade = a.grade(current, problem) if not acc.errored else False
        parse_failed = a.parse_failed(current, problem)

    return {"strategy": "L2", "item_id": iid, "passed": bool(final_grade),
            "grade_initial": bool(grade_initial), "verifier_passed": bool(verifier_passed),
            "iters_to_success": iters_to_success, "iters_done": iters_done,
            "hit_cap": not verifier_passed,
            "regressed": bool(grade_initial and not final_grade),
            "verifier_passed_but_graded_fail": bool(verifier_passed and not final_grade),
            "is_oracle": a.is_oracle, "feedback_log": feedback_log,
            "parse_failed": bool(parse_failed), "wall_ms": timer.wall_ms, **acc.totals()}
