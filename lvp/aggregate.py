import argparse
import json
import os
from collections import defaultdict

import numpy as np

from . import config, stats


def load_outcomes(runs_dir, tag=None):
    rows = []
    if not os.path.isdir(runs_dir):
        return rows
    for name in sorted(os.listdir(runs_dir)):
        if tag and tag not in name:
            continue
        path = os.path.join(runs_dir, name, "outcomes.jsonl")
        if not os.path.exists(path):
            continue
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def _group(rows):
    cells = defaultdict(lambda: defaultdict(dict))  # (task,model,strategy)->seed->item->outcome
    for r in rows:
        cells[(r["task"], r["model"], r["strategy"])][r["exp_seed"]][r["item_id"]] = r
    return cells


def _seeds_items(cell):
    seeds = sorted(cell)
    return seeds


def _binary_summary(cell):
    seeds = sorted(cell)
    per_seed_rate, tokens, walls, parse_fail, errored = [], [], [], [], []
    itemval = defaultdict(list)
    for s in seeds:
        items = cell[s]
        passed = [int(o["passed"]) for o in items.values()]
        per_seed_rate.append(np.mean(passed) if passed else float("nan"))
        for iid, o in items.items():
            itemval[iid].append(int(o["passed"]))
            tokens.append(o["total_tokens"])
            walls.append(o.get("wall_ms", 0))
            parse_fail.append(int(o.get("parse_failed", False)))
            errored.append(int(o.get("errored", False)))
    acc, lo, hi = stats.mean_ci_over_seeds(per_seed_rate)
    tpi = float(np.mean(tokens)) if tokens else 0.0
    return {
        "acc": acc, "lo": lo, "hi": hi, "per_seed_rate": per_seed_rate,
        "tokens_per_item": tpi, "wall_per_item": float(np.mean(walls)) if walls else 0.0,
        "pass_per_1k": (acc / (tpi / 1000.0)) if tpi else float("nan"),
        "parse_failed_rate": float(np.mean(parse_fail)) if parse_fail else 0.0,
        "errored_rate": float(np.mean(errored)) if errored else 0.0,
        "n_items": len({i for s in seeds for i in cell[s]}), "n_seeds": len(seeds),
        "itemval": {k: float(np.mean(v)) for k, v in itemval.items()},
        "seed0_binary": {iid: int(cell[seeds[0]][iid]["passed"]) for iid in cell[seeds[0]]},
    }


def _sample_tokens(samples):
    return [s["prompt_tokens"] + s["completion_tokens"] for s in samples]


def _n_curves(cell, pool):
    """Per-curve accuracy, item values, and token cost for n=1..pool."""
    seeds = sorted(cell)
    supports_majority = next(iter(cell[seeds[0]].values()))["supports_majority"]

    seed_rate = {"verifier": defaultdict(list), "self": defaultdict(list)}
    itemval = {"verifier": defaultdict(lambda: defaultdict(list)),
               "self": defaultdict(lambda: defaultdict(list))}
    tokens = {"verifier": defaultdict(list), "self": defaultdict(list)}

    for s in seeds:
        per_item = {"verifier": defaultdict(list), "self": defaultdict(list)}
        for iid, o in cell[s].items():
            samples = o["samples"]
            ver = stats.bestofn_verifier_curve(samples, pool)
            if supports_majority:
                slf = stats.bestofn_majority_curve(samples, pool)
            else:
                slf = _selector_curve(samples, o["selector_by_n"], pool)
            cum = np.cumsum(_sample_tokens(samples)).tolist()
            for n in range(1, pool + 1):
                if n > len(samples):
                    continue
                per_item["verifier"][n].append(ver[n - 1])
                per_item["self"][n].append(slf[n - 1])
                itemval["verifier"][n][iid].append(ver[n - 1])
                itemval["self"][n][iid].append(slf[n - 1])
                tokens["verifier"][n].append(cum[n - 1])
                sel_extra = 0
                if not supports_majority and n >= 2:
                    sel_extra = (o["selector_by_n"][str(n)]["prompt_tokens"]
                                 + o["selector_by_n"][str(n)]["completion_tokens"])
                tokens["self"][n].append(cum[n - 1] + sel_extra)
        for n in range(1, pool + 1):
            if per_item["verifier"][n]:
                seed_rate["verifier"][n].append(float(np.mean(per_item["verifier"][n])))
                seed_rate["self"][n].append(float(np.mean(per_item["self"][n])))

    out = {"supports_majority": supports_majority, "verifier": {}, "self": {}}
    for ctype in ("verifier", "self"):
        for n in range(1, pool + 1):
            rates = seed_rate[ctype][n]
            if not rates:
                continue
            acc, lo, hi = stats.mean_ci_over_seeds(rates)
            tpi = float(np.mean(tokens[ctype][n])) if tokens[ctype][n] else 0.0
            out[ctype][n] = {
                "acc": acc, "lo": lo, "hi": hi, "tokens_per_item": tpi,
                "pass_per_1k": (acc / (tpi / 1000.0)) if tpi else float("nan"),
                "itemval": {k: float(np.mean(v)) for k, v in itemval[ctype][n].items()},
            }
    return out


def _selector_curve(samples, selector_by_n, pool):
    curve = [1.0 if samples[0]["grade"] else 0.0]
    for n in range(2, pool + 1):
        if n > len(samples) or str(n) not in selector_by_n:
            curve.append(float("nan"))
            continue
        idx = selector_by_n[str(n)]["index"]
        idx = idx if 0 <= idx < len(samples) else 0
        curve.append(1.0 if samples[idx]["grade"] else 0.0)
    return curve


def _mean_calls(cell):
    vals = [o["n_calls"] for s in cell for o in cell[s].values()]
    return float(np.mean(vals)) if vals else float("nan")


def _compare(a_itemval, b_itemval):
    items = sorted(set(a_itemval) & set(b_itemval))
    a = [a_itemval[i] for i in items]
    b = [b_itemval[i] for i in items]
    res = stats.paired_bootstrap_diff(a, b)
    res["n_items"] = len(items)
    return res


def _mcnemar(a_bin, b_bin):
    items = sorted(set(a_bin) & set(b_bin))
    b = sum(1 for i in items if a_bin[i] and not b_bin[i])
    c = sum(1 for i in items if not a_bin[i] and b_bin[i])
    return {"b": b, "c": c, "p": stats.mcnemar_exact(b, c)}


def aggregate(rows, pool):
    cells = _group(rows)
    pairs = sorted({(t, m) for (t, m, _) in cells})
    summary = {}
    for task, model in pairs:
        node = {"strategies": {}, "comparisons": {}, "iterations": {}}
        bins = {}
        for strat in ("P", "L1", "L2"):
            cell = cells.get((task, model, strat))
            if cell:
                bins[strat] = _binary_summary(cell)
                node["strategies"][strat] = {k: v for k, v in bins[strat].items()
                                             if k not in ("itemval", "seed0_binary")}

        ncell = cells.get((task, model, "N"))
        curves = _n_curves(ncell, pool) if ncell else None
        matched = {}
        if curves:
            l2_calls = _mean_calls(cells[(task, model, "L2")]) if (task, model, "L2") in cells else float("nan")
            l1_calls = _mean_calls(cells[(task, model, "L1")]) if (task, model, "L1") in cells else float("nan")
            # Match best-of-N on tokens (the true compute unit). The loop's call count is
            # bimodal (most items solved in one call, some hit the cap), so rounding its
            # mean is a poor, artifact-prone match; equal tokens is the cost-fair comparison.
            l2_tokens = bins.get("L2", {}).get("tokens_per_item", float("nan"))
            l1_tokens = bins.get("L1", {}).get("tokens_per_item", float("nan"))
            n_v = _token_match(curves["verifier"], l2_tokens, pool, _clip_n(l2_calls, pool))
            n_s = _token_match(curves["self"], l1_tokens, pool, _clip_n(l1_calls, pool))
            matched = {"n_v": n_v, "n_s": n_s, "L2_mean_calls": l2_calls, "L1_mean_calls": l1_calls,
                       "n_v_call_matched": _clip_n(l2_calls, pool), "n_s_call_matched": _clip_n(l1_calls, pool),
                       "basis": "tokens"}
            node["matched"] = matched
            node["N_curves"] = {"verifier": curves["verifier"], "self": curves["self"],
                                "supports_majority": curves["supports_majority"]}
            if n_v in curves["verifier"]:
                node["strategies"]["N_v@%d" % n_v] = _curve_strategy(curves["verifier"][n_v])
            if n_s in curves["self"]:
                node["strategies"]["N_s@%d" % n_s] = _curve_strategy(curves["self"][n_s])

        node["comparisons"] = _comparisons(bins, curves, matched)
        node["iterations"] = _iterations(cells, task, model)
        summary[f"{task}|{model}"] = node
    return summary


def _token_match(curve, target_tokens, pool, fallback):
    """n whose best-of-N token cost is closest to the loop's token cost."""
    if target_tokens != target_tokens:  # nan
        return fallback
    best, best_d = None, None
    for n in range(1, pool + 1):
        if n in curve:
            d = abs(curve[n]["tokens_per_item"] - target_tokens)
            if best_d is None or d < best_d:
                best, best_d = n, d
    return best or fallback


def _clip_n(mean_calls, pool):
    if mean_calls != mean_calls:  # nan
        return pool
    return max(1, min(pool, round(mean_calls)))


def _curve_strategy(entry):
    return {k: entry[k] for k in ("acc", "lo", "hi", "tokens_per_item", "pass_per_1k")}


def _comparisons(bins, curves, matched):
    out = {}
    pvals = {}

    def add(name, res, mcn=None):
        out[name] = res
        if mcn is not None:
            out[name]["mcnemar"] = mcn
        pvals[name] = res["p"]

    if "L2" in bins and "P" in bins:
        add("L2_vs_P", _compare(bins["L2"]["itemval"], bins["P"]["itemval"]),
            _mcnemar(bins["L2"]["seed0_binary"], bins["P"]["seed0_binary"]))
    if "L1" in bins and "P" in bins:
        add("L1_vs_P", _compare(bins["L1"]["itemval"], bins["P"]["itemval"]),
            _mcnemar(bins["L1"]["seed0_binary"], bins["P"]["seed0_binary"]))
    if curves and matched:
        n_v, n_s = matched["n_v"], matched["n_s"]
        v_iv = curves["verifier"].get(n_v, {}).get("itemval")
        s_iv = curves["self"].get(n_s, {}).get("itemval")
        if v_iv and "L2" in bins:
            add("L2_vs_Nv", _compare(bins["L2"]["itemval"], v_iv))
        if s_iv and "L1" in bins:
            add("L1_vs_Ns", _compare(bins["L1"]["itemval"], s_iv))
        if s_iv and "P" in bins:
            add("Ns_vs_P", _compare(s_iv, bins["P"]["itemval"]))
        if v_iv and "P" in bins:
            add("Nv_vs_P", _compare(v_iv, bins["P"]["itemval"]))

    adj = stats.holm(pvals)
    for name in out:
        out[name]["p_holm"] = adj[name]
        out[name]["significant"] = adj[name] < 0.05 and (out[name]["lo"] > 0 or out[name]["hi"] < 0)
    return out


def _iterations(cells, task, model):
    out = {}
    l2 = cells.get((task, model, "L2"))
    if l2:
        its, hitcap, regressed, vpgf, vpass = [], [], [], [], []
        for s in l2:
            for o in l2[s].values():
                its.append(o.get("iters_to_success"))
                hitcap.append(int(o.get("hit_cap", False)))
                regressed.append(int(o.get("regressed", False)))
                vpgf.append(int(o.get("verifier_passed_but_graded_fail", False)))
                vpass.append(int(o.get("verifier_passed", False)))
        hist = {}
        for v in its:
            key = "hit_cap" if v is None else str(v)
            hist[key] = hist.get(key, 0) + 1
        out["L2"] = {"iters_to_success_hist": hist,
                     "hit_cap_rate": float(np.mean(hitcap)),
                     "regressed_rate": float(np.mean(regressed)),
                     "verifier_passed_rate": float(np.mean(vpass)),
                     "verifier_passed_but_graded_fail_rate": float(np.mean(vpgf))}
    l1 = cells.get((task, model, "L1"))
    if l1:
        selfstop, norev, regressed, idone = [], [], [], []
        for s in l1:
            for o in l1[s].values():
                selfstop.append(int(o.get("self_stopped", False)))
                norev.append(int(o.get("self_stopped_no_revision", False)))
                regressed.append(int(o.get("regressed", False)))
                idone.append(o.get("iters_done", 0))
        out["L1"] = {"self_stopped_rate": float(np.mean(selfstop)),
                     "self_stopped_no_revision_rate": float(np.mean(norev)),
                     "regressed_rate": float(np.mean(regressed)),
                     "mean_iters_done": float(np.mean(idone))}
    return out


def main():
    ap = argparse.ArgumentParser(description="Aggregate run outcomes into summary tables.")
    ap.add_argument("--runs-dir", default=None)
    ap.add_argument("--tag", default=None, help="only runs whose id contains this substring")
    ap.add_argument("--out", default=None)
    ap.add_argument("--config", default=None)
    args = ap.parse_args()

    cfg = config.load(args.config)
    runs_dir = args.runs_dir or config.abspath(cfg, "runs_dir")
    out_dir = args.out or config.abspath(cfg, "reports_dir")
    os.makedirs(out_dir, exist_ok=True)

    rows = load_outcomes(runs_dir, args.tag)
    summary = aggregate(rows, cfg["budgets"]["M"])
    summary["_meta"] = {"runs_dir": os.path.basename(os.path.normpath(runs_dir)), "tag": args.tag,
                        "n_outcomes": len(rows),
                        "pool_M": cfg["budgets"]["M"], "K1": cfg["budgets"]["K1"],
                        "K2": cfg["budgets"]["K2"], "seeds": cfg["seeds"]["experiment_seeds"]}
    with open(os.path.join(out_dir, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    write_tables(summary, os.path.join(out_dir, "tables.md"))
    print(f"wrote {os.path.join(out_dir, 'summary.json')} and tables.md ({len(rows)} outcomes)")


def write_tables(summary, path):
    lines = ["# Aggregated results\n"]
    meta = summary.get("_meta", {})
    lines.append(f"Outcomes: {meta.get('n_outcomes')} | seeds: {meta.get('seeds')} | "
                 f"M={meta.get('pool_M')} K1={meta.get('K1')} K2={meta.get('K2')}\n")
    for cell, node in summary.items():
        if cell == "_meta":
            continue
        lines.append(f"\n## {cell}\n")
        lines.append("| strategy | acc | 95% CI | tokens/item | pass/1k tok |")
        lines.append("|---|---|---|---|---|")
        for s, v in node["strategies"].items():
            lines.append(f"| {s} | {v['acc']:.3f} | [{v['lo']:.3f}, {v['hi']:.3f}] | "
                         f"{v['tokens_per_item']:.0f} | {v['pass_per_1k']:.3f} |")
        if node.get("matched"):
            m = node["matched"]
            lines.append(f"\nMatched n: N_v@{m['n_v']} (L2 mean calls {m['L2_mean_calls']:.2f}), "
                         f"N_s@{m['n_s']} (L1 mean calls {m['L1_mean_calls']:.2f})\n")
        if node["comparisons"]:
            lines.append("\n| comparison | diff | 95% CI | p | p(Holm) | sig |")
            lines.append("|---|---|---|---|---|---|")
            for name, c in node["comparisons"].items():
                lines.append(f"| {name} | {c['diff']:+.3f} | [{c['lo']:+.3f}, {c['hi']:+.3f}] | "
                             f"{c['p']:.3f} | {c['p_holm']:.3f} | {'yes' if c['significant'] else 'no'} |")
        it = node.get("iterations", {})
        if it.get("L2"):
            lines.append(f"\nL2 iters-to-success: {it['L2']['iters_to_success_hist']}; "
                         f"hit-cap {it['L2']['hit_cap_rate']:.2f}; regressed {it['L2']['regressed_rate']:.2f}; "
                         f"verifier-pass-but-graded-fail {it['L2']['verifier_passed_but_graded_fail_rate']:.2f}")
        if it.get("L1"):
            lines.append(f"L1 self-stop {it['L1']['self_stopped_rate']:.2f} "
                         f"(no-revision {it['L1']['self_stopped_no_revision_rate']:.2f}); "
                         f"regressed {it['L1']['regressed_rate']:.2f}")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
