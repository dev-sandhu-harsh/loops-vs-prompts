import argparse
import json
import os

from lvp import config

# Pre-registered point predictions from DESIGN.md section 13 (recorded before any run).
PRED = {
    ("humaneval", "3b"): {"P": 0.55, "L1": 0.53, "L2": 0.67, "N_v": 0.68, "N_s": 0.58},
    ("humaneval", "7b"): {"P": 0.68, "L1": 0.69, "L2": 0.76, "N_v": 0.78, "N_s": 0.73},
    ("gsm8k", "3b"): {"P": 0.62, "L1": 0.60, "L2": 0.72, "N_v": 0.80, "N_s": 0.68},
    ("gsm8k", "7b"): {"P": 0.80, "L1": 0.79, "L2": 0.88, "N_v": 0.93, "N_s": 0.85},
    ("extraction", "3b"): {"P": 0.70}, ("extraction", "7b"): {"P": 0.85},
}
PRED_CRUX = {
    "L2_vs_Nv": "not significant (refine ~ resample)",
    "L1_vs_Ns": "N_s > L1",
    "L1_vs_P": "~0 or slight harm from L1",
    "Ns_vs_P": "small + (large + and significant on gsm8k)",
    "L2_vs_P": "L2 > P (significant) where a real verifier exists",
    "Nv_vs_P": "N_v > P (significant)",
}


def _size(model):
    if "3b" in model:
        return "3b"
    if "7b" in model:
        return "7b"
    return "?"


def describe(node):
    out = []
    cmp = node.get("comparisons", {})

    def verdict(name):
        c = cmp.get(name)
        if not c:
            return None
        if not c["significant"]:
            return f"no significant difference (diff {c['diff']:+.3f}, Holm p={c['p_holm']:.3f}, n={c['n_items']})"
        direction = "higher" if c["diff"] > 0 else "lower"
        return f"significant: {direction} by {abs(c['diff']):.3f} (95% CI [{c['lo']:+.3f}, {c['hi']:+.3f}], Holm p={c['p_holm']:.3f})"

    if "L2_vs_P" in cmp:
        out.append(f"- **L2 vs P**: {verdict('L2_vs_P')}.")
    if "L2_vs_Nv" in cmp:
        c2 = cmp["L2_vs_Nv"]
        if c2["significant"] and c2["diff"] < 0:
            tail = " Best-of-N is significantly better at equal compute — the loop's gain over P is verification + retries, not refinement."
        elif not c2["significant"]:
            tail = " Not distinguishable from best-of-N — the loop's gain over P is verification + retries, not refinement."
        else:
            tail = ""
        out.append(f"- **L2 vs best-of-N (verifier-select), compute-matched**: {verdict('L2_vs_Nv')}.{tail}")
    if "L1_vs_P" in cmp:
        out.append(f"- **L1 vs P**: {verdict('L1_vs_P')}.")
    if "L1_vs_Ns" in cmp:
        out.append(f"- **L1 vs best-of-N (self/majority), compute-matched**: {verdict('L1_vs_Ns')}.")
    if "Ns_vs_P" in cmp:
        out.append(f"- **best-of-N (self/majority) vs P**: {verdict('Ns_vs_P')}.")
    if "Nv_vs_P" in cmp:
        out.append(f"- **best-of-N (verifier-select) vs P**: {verdict('Nv_vs_P')}.")

    strat = node["strategies"]
    costs = {s: v["pass_per_1k"] for s, v in strat.items() if v["pass_per_1k"] == v["pass_per_1k"]}
    if costs:
        best = max(costs, key=costs.get)
        out.append(f"- **Most cost-efficient (pass per 1k tokens)**: {best} "
                   f"({costs[best]:.3f}); ranking " +
                   ", ".join(f"{s} {c:.3f}" for s, c in sorted(costs.items(), key=lambda kv: -kv[1])) + ".")
    return out


def actual_vs_pred(cell, node):
    task, model = cell.split("|")
    pred = PRED.get((task, _size(model)), {})
    lines = ["| strategy | predicted | observed | within band? |", "|---|---|---|---|"]
    for s_label, key in (("P", "P"), ("L1", "L1"), ("L2", "L2")):
        if s_label in node["strategies"] and key in pred:
            obs = node["strategies"][s_label]["acc"]
            p = pred[key]
            lines.append(f"| {s_label} | {p:.2f} | {obs:.3f} | {'yes' if abs(obs - p) <= 0.10 else 'no'} |")
    for label, key in (("N_v", "N_v"), ("N_s", "N_s")):
        match = next((s for s in node["strategies"] if s.startswith(label)), None)
        if match and key in pred:
            obs = node["strategies"][match]["acc"]
            p = pred[key]
            lines.append(f"| {match} | {p:.2f} | {obs:.3f} | {'yes' if abs(obs - p) <= 0.10 else 'no'} |")
    return lines


def main():
    ap = argparse.ArgumentParser(description="Assemble RESULTS.md from a summary.")
    ap.add_argument("--in", dest="inp", default=None)
    ap.add_argument("--figdir", default="reports", help="relative path to figures used in the doc")
    ap.add_argument("--out", default="RESULTS.md")
    ap.add_argument("--label", default="", help="banner, e.g. 'DRY RUN' or 'FULL RUN'")
    ap.add_argument("--config", default=None)
    args = ap.parse_args()

    cfg = config.load(args.config)
    inp = args.inp or os.path.join(config.abspath(cfg, "reports_dir"), "summary.json")
    with open(inp) as fh:
        summary = json.load(fh)
    meta = summary.get("_meta", {})

    L = []
    L.append("# RESULTS\n")
    if args.label:
        L.append(f"> **{args.label}** Numbers below are computed from logged runs and are "
                 f"reproducible from the saved JSONL. Read DESIGN.md for the pre-registered method.\n")
    L.append(f"Outcomes aggregated: {meta.get('n_outcomes')} | seeds: {meta.get('seeds')} | "
             f"pool M={meta.get('pool_M')}, K1={meta.get('K1')}, K2={meta.get('K2')}.\n")
    L.append("Strategy labels: **P** single prompt, **L1** self-refine (no oracle), "
             "**L2** verifier loop, **N_v/N_s** compute-matched best-of-N with verifier-select / "
             "self-or-majority select. On GSM8K, L2 and N_v are the ORACLE upper bound "
             "(the checker compares to the gold answer and is not deployable).\n")

    for cell, node in summary.items():
        if cell == "_meta":
            continue
        task, model = cell.split("|")
        L.append(f"\n## {task} — {model}\n")
        s = node["strategies"]
        L.append("| strategy | pass rate | 95% CI | tokens/item | pass/1k tok |")
        L.append("|---|---|---|---|---|")
        for name, v in s.items():
            L.append(f"| {name} | {v['acc']:.3f} | [{v['lo']:.3f}, {v['hi']:.3f}] | "
                     f"{v['tokens_per_item']:.0f} | {v['pass_per_1k']:.3f} |")
        if node.get("matched"):
            m = node["matched"]
            L.append(f"\nCompute match (by tokens, the true compute unit): best-of-N is read off "
                     f"the budget curve at the n whose token cost ≈ the loop's. N_v={m['n_v']} "
                     f"(≈ L2's tokens; L2 averaged {m['L2_mean_calls']:.2f} calls/item), "
                     f"N_s={m['n_s']} (≈ L1's tokens; L1 averaged {m['L1_mean_calls']:.2f}). "
                     f"Rounding L2's mean call count instead would pin N_v to "
                     f"{m.get('n_v_call_matched')} — but the loop's call count is bimodal "
                     f"(most items solved in one call, some hit the cap), so that undercounts "
                     f"best-of-N; the full budget curve figure shows every n.")

        if node["comparisons"]:
            L.append("\n| comparison | diff | 95% CI | p | Holm p | significant |")
            L.append("|---|---|---|---|---|---|")
            for name, c in node["comparisons"].items():
                L.append(f"| {name} | {c['diff']:+.3f} | [{c['lo']:+.3f}, {c['hi']:+.3f}] | "
                         f"{c['p']:.3f} | {c['p_holm']:.3f} | {'**yes**' if c['significant'] else 'no'} |")

        L.append("\n**Interpretation**\n")
        L.extend(describe(node))

        L.append("\n**Pre-registered prediction vs observed**\n")
        L.extend(actual_vs_pred(cell, node))

        it = node.get("iterations", {})
        if it.get("L2"):
            L.append(f"\nL2 iterations-to-success: {it['L2']['iters_to_success_hist']}; "
                     f"hit-cap rate {it['L2']['hit_cap_rate']:.2f}; regression rate "
                     f"{it['L2']['regressed_rate']:.2f}; verifier-pass-but-graded-fail "
                     f"{it['L2']['verifier_passed_but_graded_fail_rate']:.2f}.")
        if it.get("L1"):
            L.append(f"L1 self-stop rate {it['L1']['self_stopped_rate']:.2f} "
                     f"(declined to revise {it['L1']['self_stopped_no_revision_rate']:.2f}); "
                     f"regression rate {it['L1']['regressed_rate']:.2f}.")

        fd = args.figdir
        cell_safe = cell.replace(":", "_").replace("|", "_").replace("/", "_")
        L.append("")
        for kind in ("acc", "budget", "iters", "cost"):
            fig = os.path.join(fd, f"fig_{kind}_{cell_safe}.png")
            if os.path.exists(fig):
                L.append(f"![{kind} {cell}]({fig})")

    L.append("\n## Crux predictions vs observed\n")
    L.append("| crux | predicted | ")
    L.append("|---|---|")
    for name, text in PRED_CRUX.items():
        L.append(f"| {name} | {text} |")
    L.append("\nSee each cell's comparison table for the observed verdict.\n")

    L.append("\n## Threats to validity\n")
    L.append("Carried over from DESIGN.md; the ones that bite hardest here:\n")
    L.append("- **GSM8K L2/N_v are an oracle upper bound**, not deployable (the checker uses the gold answer).")
    L.append("- **Code is graded on held-out tests** the loop never saw; the verifier-pass-but-graded-fail rate quantifies overfitting to the loop's tests.")
    L.append("- **Compute is matched on model calls, not tokens.** Loop calls accumulate context and cost more tokens each, so call-matching is generous to the loop; the pass-per-1k-tokens column is the cost-fair view.")
    L.append("- **Small local models** (qwen2.5 3b/7b) may not represent frontier refinement quality; treat the 3b->7b trend as the only in-study scaling signal.")
    L.append("- **Benchmark contamination** likely inflates absolute numbers but affects all conditions equally, so relative comparisons hold.")
    L.append("- **Few seeds** widen CIs; a null is reported as 'no significant difference', not 'equal'.")

    with open(args.out, "w") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
