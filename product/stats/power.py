"""Power calculations for spec amendment 01 (reproducible; uses no confirmatory data).

Normal approximation, one-sided test, 80% power.
- One-sample (H1, H2): n_eff = ((z_a + z_b) * sigma / delta)^2.
- Two-group difference (H3): MDE = (z_a + z_b) * sigma * sqrt(deff) * sqrt(1/(n q) + 1/(n (1-q))),
  where q is the social-first share and deff = 1 + (m - 1) * ICC is the date-clustering design effect.
  This ignores the H3 stratification weights, so it is a slightly optimistic floor.

Usage: python product/stats/power.py [path/to/development/summary.json]
"""
from __future__ import annotations

import json
import math
import sys

from scipy.stats import norm

ALPHA = 0.05
POWER = 0.80
K_HOLM = 3  # Holm across H1-H3: the first (strictest) step tests at alpha / 3


def z_sum(alpha: float, power: float = POWER) -> float:
    return norm.ppf(1 - alpha) + norm.ppf(power)


def n_eff_one_sample(sigma: float, delta: float, alpha: float = ALPHA) -> float:
    return (z_sum(alpha) * sigma / delta) ** 2


def mde_two_group(sigma: float, n: float, share: float, deff: float = 1.0, alpha: float = ALPHA) -> float:
    se = sigma * math.sqrt(deff) * math.sqrt(1 / (n * share) + 1 / (n * (1 - share)))
    return z_sum(alpha) * se


def table(summary: dict | None = None) -> dict:
    out = {"alpha": ALPHA, "alpha_holm_strictest": ALPHA / K_HOLM, "power": POWER, "one_sided": True}
    out["original_spec"] = {
        "sigma": 0.025, "delta": 0.005,
        "n_eff_correct": n_eff_one_sample(0.025, 0.005),
        "n_eff_stated": 620,
        "sigma_implied_by_620": 0.005 * math.sqrt(620) / z_sum(ALPHA),
    }
    grid = {}
    for sigma in (0.0205, 0.025, 0.026, 0.04):
        for delta in (0.005, 0.01):
            grid[f"sigma={sigma:.4f},delta={delta:.3f}"] = {
                "alpha_.05": n_eff_one_sample(sigma, delta),
                "alpha_holm_strictest": n_eff_one_sample(sigma, delta, ALPHA / K_HOLM),
            }
    out["one_sample_n_eff"] = grid
    if summary:
        h1 = summary["H1_post"]
        sigma, n, deff = h1["sd"], h1["n"], h1["n"] / h1["n_eff"]
        out["h3_inputs"] = {"sigma_post": sigma, "n": n, "deff": deff, "source": "development (2024-25) H1_post"}
        out["h3_mde_holm_strictest"] = {
            f"share={q:.2f}": mde_two_group(sigma, n, q, deff, ALPHA / K_HOLM) for q in (0.05, 0.10, 0.20, 0.30)
        }
    return out


if __name__ == "__main__":
    s = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else None
    print(json.dumps(table(s), indent=2))
