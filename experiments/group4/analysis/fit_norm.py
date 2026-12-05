#!/usr/bin/env python3
"""Group 4 lab, plan task 3.2: fit v6's reaction norm on the training seeds.

    python experiments/group4/analysis/fit_norm.py [--min-stalk 0.6]

With --min-stalk X the candidates are restricted to stalk >= X and the outputs are named norm_fit_minstalk.*
(v6.1: never give less than v5 did; DECISIONS.md, 2026-12-05).

Reads   results/train-v6/{clonal,mixed}/tune-s<stalk>-p<sporulation>/b*_g40.csv
        (sweep.sh, seeds 1-10, growth 40, ORACLE belief, norm "fixed")
Writes  results/analysis/norm_fit.csv  every candidate's mean survival and satisfaction per blight level
        results/analysis/norm_fit.md   the chosen row per blight level, and the Go table for sense.go

The rule was fixed before the runs (DECISIONS.md, 2026-12-05): per blight level, the candidate with the
highest survival averaged over the clonal and mixed populations; among those within 0.5 pp of the best,
the highest mean satisfaction.
"""
from __future__ import annotations

import sys

import pandas as pd

import analyse as a1

a1.GRIDS = [a1.RESULTS / "train-v6"]
TIE = 0.005  # 0.5 pp of survival


def gene(code: str) -> float:
    """'03' -> 0.3, '10' -> 1.0, '0' -> 0.0, '05' -> 0.5."""
    return int(code) / 10 if len(code) > 1 else float(code)


def main():
    worlds = a1.load_worlds()
    worlds = worlds[worlds.genotype.str.startswith("tune-")].copy()
    parsed = worlds.genotype.str.extract(r"tune-s(\d+)-p(\d+)")
    worlds["stalk"] = parsed[0].map(gene)
    worlds["sporulation"] = parsed[1].map(gene)
    min_stalk = float(sys.argv[sys.argv.index("--min-stalk") + 1]) if "--min-stalk" in sys.argv else 0.0
    worlds = worlds[worlds.stalk >= min_stalk - 1e-9]
    suffix = "_minstalk" if min_stalk > 0 else ""
    per_pop = worlds.groupby(["blight", "stalk", "sporulation", "pop"])[["survival", "satisfaction"]].mean()
    seeds = worlds.groupby(["blight", "stalk", "sporulation", "pop"]).seed.nunique()
    table = per_pop.unstack("pop")
    table.columns = [f"{m}_{p}" for m, p in table.columns]
    table["survival"] = per_pop.survival.groupby(level=[0, 1, 2]).mean()
    table["satisfaction"] = per_pop.satisfaction.groupby(level=[0, 1, 2]).mean()
    table["seeds"] = seeds.groupby(level=[0, 1, 2]).min()
    table = table.reset_index()
    a1.OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(a1.OUT / f"norm_fit{suffix}.csv", index=False)

    chosen = []
    for b, x in table.groupby("blight"):
        near = x[x.survival >= x.survival.max() - TIE]
        best = near.loc[near.satisfaction.idxmax()]
        chosen.append(best)
    chosen = pd.DataFrame(chosen)

    L = ["# v6 reaction norm, fitted on training seeds 1-10 (plan task 3.2)"
         + (f", candidates with stalk >= {min_stalk:g} (v6.1)" if min_stalk else ""), "",
         "Growth 40, ORACLE belief, clonal and mixed. Survival and satisfaction are averaged over the two populations. "
         "Rule (DECISIONS.md): highest survival; among those within 0.5 pp of it, highest satisfaction.", "",
         "| Blight | stalk | sporulation | survival | satisfaction | clonal survival | mixed survival | runners-up within 0.5 pp |",
         "|---|---|---|---|---|---|---|---|"]
    for _, r in chosen.iterrows():
        x = table[table.blight == r.blight]
        near = x[(x.survival >= x.survival.max() - TIE) & ~((x.stalk == r.stalk) & (x.sporulation == r.sporulation))]
        others = ", ".join(f"{s:g}/{p:g}" for s, p in zip(near.stalk, near.sporulation)) or "none"
        L.append(f"| {100 * r.blight:.0f}% | {r.stalk:g} | {r.sporulation:g} | {100 * r.survival:.2f}% | {r.satisfaction:.2f} | "
                 f"{100 * r.survival_clonal:.2f}% | {100 * r.survival_mixed:.2f}% | {others} |")
    L += ["", "Every candidate (survival %, mean of the two populations):", "",
          "| Blight | " + " | ".join(f"{s:g}/{p:g}" for s, p in table[["stalk", "sporulation"]].drop_duplicates().itertuples(index=False)) + " |",
          "|---|" + "---|" * len(table[["stalk", "sporulation"]].drop_duplicates())]
    for b, x in table.groupby("blight"):
        L.append(f"| {100 * b:.0f}% | " + " | ".join(f"{100 * v:.2f}" for v in x.survival) + " |")
    L += ["", "Go rows for `reactionNorm` in teams/group-4/sense.go:", "", "```go"]
    L += [f"\t\t{{{r.blight:.2f}, {r.stalk:.1f}, {r.sporulation:.1f}}}," for _, r in chosen.iterrows()]
    L += ["```", ""]
    (a1.OUT / f"norm_fit{suffix}.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
