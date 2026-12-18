"""Read-only check: apply spec §5's labelling rule to a run's summary.json. Changes nothing.

    python product/eval/check_labels.py <path>/summary.json

Rule (spec §5, frozen): one-sided tests, Holm across H1-H3, alpha = 0.05.
  - Holm p < 0.05                      -> "significant"
  - otherwise, 90% CI inside +-1 pt    -> "no meaningful effect (+-1 pt)"
  - otherwise                          -> "inconclusive" ("inconclusive (underpowered)" if MDE > 0.5 pts, §6 rule 4)
summary.json stores a 90% check for H1/H2 (equivalent_within_1pt) but only a 95% CI for H3. A 95% CI inside
+-1 pt implies the 90% CI is too; if the 95% CI is not inside, the H3 label cannot be decided from the file and
this says so instead of guessing.
Also checks the run's role, spec hash and cutoff against spec/FROZEN.txt, and recomputes Holm from the raw p-values.
Sensitivities are shown with unadjusted p and are never labelled.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HYP = [("H1_post", "H1 post-report move"), ("H2_pre", "H2 pre-report move"), ("H3_post_diff", "H3 social-first − other")]
EQ, ALPHA, PT = 0.01, 0.05, 100  # estimates are in probability units; 1 pt = 0.01


def holm(ps: dict[str, float]) -> dict[str, float]:
    out, run, m = {}, 0.0, len(ps)
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda kv: kv[1])):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = run
    return out


def label(r: dict, p_holm: float | None, mde_pts: float | None) -> str:
    if p_holm is None:
        return "NO HOLM P IN FILE"
    if p_holm < ALPHA:
        return "significant"
    lo, hi = r["ci95"]
    if r.get("equivalent_within_1pt") is True or (-EQ < lo and hi < EQ):
        return "no meaningful effect (±1 pt)"
    if r.get("equivalent_within_1pt") is None:
        return "UNDECIDED from file: 95% CI not inside ±1 pt and no 90% CI stored. Compute the 90% CI before labelling"
    return "inconclusive (underpowered)" if mde_pts and mde_pts > 0.5 else "inconclusive"


def pfmt(p):
    return "p ?" if p is None else "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def fmt(r):
    lo, hi = r["ci95"]
    return f"{r['estimate'] * PT:+.2f} pts [{lo * PT:+.2f}, {hi * PT:+.2f}]"


def main():
    s = json.loads(Path(sys.argv[1]).read_text())
    frozen = (ROOT / "spec" / "FROZEN.txt").read_text().split()
    print(f"role: {s.get('role')}   cutoff: {s.get('cutoff')}   spec: {str(s.get('spec_sha256'))[:12]}…")
    print(f"  frozen spec:  {frozen[0][:12]}…  cutoff {frozen[1]}")
    problems = []
    if s.get("role") != "confirmatory":
        problems.append(f"role is {s.get('role')!r}, not 'confirmatory'")
    if s.get("spec_sha256") != frozen[0]:
        problems.append("spec hash in the run does not match FROZEN.txt")
    if str(s.get("cutoff")) != frozen[1]:
        problems.append(f"cutoff {s.get('cutoff')} does not match FROZEN.txt ({frozen[1]})")
    raw = {k: s[k]["p_one_sided"] for k, _ in HYP if "p_one_sided" in s.get(k, {})}
    mine, theirs = holm(raw), s.get("holm", {})
    mde = (s.get("h3_power") or {}).get("mde_pts")
    print("\n## Hypotheses (Holm family of 3)")
    for k, name in HYP:
        r = s.get(k, {})
        if "estimate" not in r:
            print(f"- {name}: NOT IN FILE ({r.get('note', 'missing')})")
            problems.append(f"{k} missing")
            continue
        ph = theirs.get(k)
        if ph is not None and k in mine and abs(ph - mine[k]) > 1e-3 * max(ph, 1e-6) + 1e-6:
            problems.append(f"{k}: Holm p in file {ph:.4g} ≠ recomputed {mine[k]:.4g}")
        n = r.get("n") or f"{r.get('n_social_first')} vs {r.get('n_other')}"
        pstr = "p < 0.001" if ph is not None and ph < 0.001 else f"p = {ph:.3f}" if ph is not None else "p ?"
        print(f"- {name}: {fmt(r)}, n = {n}, Holm {pstr} → **{label(r, ph, mde if k == 'H3_post_diff' else None)}**")
    if len(raw) < 3:
        print(f"  (Holm over {len(raw)} hypotheses here; the spec's family is 3. Holm p in the file is used as is.)")
    print("\n## Sensitivities (unadjusted p; not tests, never relabel H1–H3)")
    for name, block in (s.get("sensitivities") or {}).items():
        parts = [f"{k.split('_')[0]} {fmt(v)} {pfmt(v.get('p_one_sided'))}" for k, v in block.items()
                 if k != "H3_sample" and v.get("estimate") is not None and v.get("ci95")]
        print(f"- {name}: " + ("; ".join(parts) if parts else "no estimates"))
    print("\n## Checks")
    print("\n".join(f"- PROBLEM: {p}" for p in problems) if problems else "- role, spec hash, cutoff and Holm all consistent")


if __name__ == "__main__":
    main()
