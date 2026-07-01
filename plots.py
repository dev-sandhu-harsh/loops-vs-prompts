import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from lvp import config


def _safe(name):
    return name.replace(":", "_").replace("|", "_").replace("/", "_")


def _yerr(entries):
    lo = [max(0.0, e["acc"] - e["lo"]) for e in entries]
    hi = [max(0.0, e["hi"] - e["acc"]) for e in entries]
    return [lo, hi]


def plot_accuracy(cell, node, out_dir):
    strat = node["strategies"]
    names = list(strat)
    entries = [strat[n] for n in names]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(names, [e["acc"] for e in entries], yerr=_yerr(entries), capsize=4,
           color="#4C72B0")
    ax.set_ylabel("pass rate (held-out)")
    ax.set_ylim(0, 1)
    ax.set_title(f"Accuracy with 95% CI — {cell}")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"fig_acc_{_safe(cell)}.png"), dpi=120)
    plt.close(fig)


def plot_budget_curve(cell, node, out_dir):
    curves = node.get("N_curves")
    if not curves:
        return
    fig, ax = plt.subplots(figsize=(7, 4))
    for ctype, color, label in (("verifier", "#55A868", "best-of-N (verifier-select)"),
                                ("self", "#C44E52", "best-of-N (self/majority)")):
        data = curves[ctype]
        ns = sorted(int(n) for n in data)
        if not ns:
            continue
        acc = [data[str(n) if str(n) in data else n]["acc"] for n in ns]
        lo = [data[n if n in data else str(n)]["lo"] for n in ns]
        hi = [data[n if n in data else str(n)]["hi"] for n in ns]
        ax.plot(ns, acc, marker="o", color=color, label=label)
        ax.fill_between(ns, lo, hi, color=color, alpha=0.15)

    strat = node["strategies"]
    matched = node.get("matched", {})
    if "L2" in strat and matched.get("L2_mean_calls") == matched.get("L2_mean_calls"):
        ax.scatter([matched["L2_mean_calls"]], [strat["L2"]["acc"]], color="#55A868",
                   marker="*", s=200, edgecolor="black", zorder=5, label="L2 (verifier loop)")
    if "L1" in strat and matched.get("L1_mean_calls") == matched.get("L1_mean_calls"):
        ax.scatter([matched["L1_mean_calls"]], [strat["L1"]["acc"]], color="#C44E52",
                   marker="*", s=200, edgecolor="black", zorder=5, label="L1 (self-refine)")
    if "P" in strat:
        ax.axhline(strat["P"]["acc"], color="gray", linestyle="--", label="P (single prompt)")

    ax.set_xlabel("model calls / samples (n)")
    ax.set_ylabel("pass rate (held-out)")
    ax.set_ylim(0, 1)
    ax.set_title(f"Accuracy vs budget — {cell}")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"fig_budget_{_safe(cell)}.png"), dpi=120)
    plt.close(fig)


def plot_iterations(cell, node, out_dir):
    l2 = node.get("iterations", {}).get("L2")
    if not l2:
        return
    hist = l2["iters_to_success_hist"]
    order = [k for k in ("0", "1", "2", "3", "4", "5") if k in hist] + (["hit_cap"] if "hit_cap" in hist else [])
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(order, [hist[k] for k in order], color="#8172B3")
    ax.set_xlabel("iterations to first verifier pass")
    ax.set_ylabel("items")
    ax.set_title(f"L2 iterations-to-success — {cell}")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"fig_iters_{_safe(cell)}.png"), dpi=120)
    plt.close(fig)


def plot_cost(cell, node, out_dir):
    strat = node["strategies"]
    names = [n for n in strat if strat[n]["pass_per_1k"] == strat[n]["pass_per_1k"]]
    if not names:
        return
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(names, [strat[n]["pass_per_1k"] for n in names], color="#CCB974")
    ax.set_ylabel("pass rate per 1k tokens")
    ax.set_title(f"Cost-adjusted accuracy — {cell}")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"fig_cost_{_safe(cell)}.png"), dpi=120)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="Render figures from an aggregated summary.")
    ap.add_argument("--in", dest="inp", default=None, help="path to summary.json")
    ap.add_argument("--out", default=None)
    ap.add_argument("--config", default=None)
    args = ap.parse_args()

    cfg = config.load(args.config)
    out_dir = args.out or config.abspath(cfg, "reports_dir")
    inp = args.inp or os.path.join(out_dir, "summary.json")
    os.makedirs(out_dir, exist_ok=True)

    with open(inp) as fh:
        summary = json.load(fh)
    for cell, node in summary.items():
        if cell == "_meta":
            continue
        plot_accuracy(cell, node, out_dir)
        plot_budget_curve(cell, node, out_dir)
        plot_iterations(cell, node, out_dir)
        plot_cost(cell, node, out_dir)
    print(f"wrote figures to {out_dir}")


if __name__ == "__main__":
    main()
