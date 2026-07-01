import math
from itertools import combinations

import numpy as np

# Two-sided 95% t critical values; falls back to the normal approximation past df=30.
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
        8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
        15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042}


def t_crit(df):
    if df <= 0:
        return float("nan")
    if df in _T95:
        return _T95[df]
    if df > 30:
        return 1.96
    keys = sorted(_T95)
    lo = max(k for k in keys if k <= df)
    return _T95[lo]


def mean_ci_over_seeds(values):
    """Mean and 95% CI across seed-level rates (t-interval, R-1 df)."""
    arr = np.asarray(values, dtype=float)
    n = len(arr)
    mean = float(arr.mean()) if n else float("nan")
    if n < 2:
        return mean, mean, mean
    se = arr.std(ddof=1) / math.sqrt(n)
    h = t_crit(n - 1) * se
    return mean, max(0.0, mean - h), min(1.0, mean + h)  # pass rate is bounded in [0,1]


def paired_bootstrap_diff(a, b, n_boot=10000, seed=12345):
    """Bootstrap the paired difference mean(a-b) over items. Returns dict with CI and p."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    diff = a - b
    k = len(diff)
    if k == 0:
        return {"diff": float("nan"), "lo": float("nan"), "hi": float("nan"), "p": float("nan")}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_boot, k))
    boots = diff[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = 2.0 * min((boots <= 0).mean(), (boots >= 0).mean())
    return {"diff": float(diff.mean()), "lo": float(lo), "hi": float(hi), "p": float(min(p, 1.0))}


def mcnemar_exact(b, c):
    """Exact two-sided McNemar p-value for discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n)
    return float(min(1.0, 2.0 * tail))


def holm(pvalues):
    """Holm-Bonferroni adjusted p-values for a dict {name: p}."""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted = {}
    running = 0.0
    for rank, (name, p) in enumerate(items):
        val = min(1.0, (m - rank) * p)
        running = max(running, val)
        adjusted[name] = running
    return adjusted


def bestofn_verifier_curve(samples, pool):
    """Expected held-out grade of the verifier-selected sample, exact over subsets.

    samples: list of dicts with 'grade' (held-out bool) and 'loop_pass' (bool).
    Returns list indexed by n-1 for n in 1..pool.
    """
    grade = [1.0 if s["grade"] else 0.0 for s in samples]
    passes = [s["loop_pass"] for s in samples]
    m = len(samples)
    out = []
    for n in range(1, pool + 1):
        if n > m:
            out.append(float("nan"))
            continue
        vals = []
        for subset in combinations(range(m), n):
            chosen = [i for i in subset if passes[i]]
            if chosen:
                vals.append(sum(grade[i] for i in chosen) / len(chosen))
            else:
                vals.append(sum(grade[i] for i in subset) / n)
        out.append(sum(vals) / len(vals))
    return out


def bestofn_majority_curve(samples, pool):
    """Expected grade of the majority-key selected sample, exact over subsets."""
    keys = [s["majority_key"] for s in samples]
    grade = {}
    for s in samples:
        grade[s["majority_key"]] = 1.0 if s["grade"] else 0.0
    grade[None] = 0.0
    m = len(samples)
    out = []
    for n in range(1, pool + 1):
        if n > m:
            out.append(float("nan"))
            continue
        vals = []
        for subset in combinations(range(m), n):
            counts = {}
            for i in subset:
                counts[keys[i]] = counts.get(keys[i], 0) + 1
            top = max(counts.values())
            tied = [k for k, v in counts.items() if v == top]
            vals.append(sum(grade[k] for k in tied) / len(tied))
        out.append(sum(vals) / len(vals))
    return out
