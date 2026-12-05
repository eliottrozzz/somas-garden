#!/usr/bin/env python3
"""Group 4 lab, plan task 3.4: the submission gate.

    python experiments/group4/analysis/gate.py [V5_DIR V6_DIR NAME]

Defaults: gate-v5 gate-v6 gate (v6 as fitted, seeds 101-120). For v6.1 (DECISIONS.md): gate-s121-v5 gate-s121-v61
gate-v61-s121, and gate-v5 gate-v61 gate-v61.

Reads   results/gate-v5/mixed/wt/       Dicty v5 (built from commit 4632f8e), seeds 101-120
        results/gate-v6/mixed/plastic/  Dicty v6 as submitted, the same seeds
        at the default world (4%, growth 40) and the team's harsh world (5%, growth 35)
Writes  results/analysis/gate.md

Rule (DECISIONS.md, 2026-12-05): PLASTIC passes a world if neither 95% bootstrap CI of PLASTIC - WT, paired by
seed, for survival or for satisfaction, lies entirely below 0.
"""
from __future__ import annotations

import sys

import analyse as a1

V5, V6, NAME = sys.argv[1:4] if len(sys.argv) >= 4 else ("gate-v5", "gate-v6", "gate")
a1.GRIDS = [a1.RESULTS / V5, a1.RESULTS / V6]
WORLDS = {(0.04, 40): "default (4%, growth 40)", (0.05, 35): "harsh (5%, growth 35)"}


def main():
    w = a1.load_worlds()
    L = [f"# Submission gate: PLASTIC ({V6}) vs WT ({V5}), mixed population", "",
         "Rule (DECISIONS.md): pass if neither 95% CI of PLASTIC − WT (survival, satisfaction) lies entirely below 0.", "",
         "| World | seeds | WT survival | PLASTIC survival | Δ survival [95% CI] | WT satisfaction | PLASTIC satisfaction | "
         "Δ satisfaction [95% CI] | world survival WT → PLASTIC | gate |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    passed = True
    for (b, g), name in WORLDS.items():
        x = w[(w.blight == b) & (w.growth == g) & (w["pop"] == "mixed")]
        wt = x[x.genotype == "wt"].set_index("seed")
        pl = x[x.genotype == "plastic"].set_index("seed")
        seeds = wt.index.intersection(pl.index)
        L[0] = L[0] if "seeds" in L[0] else L[0] + f", seeds {seeds.min()}-{seeds.max()}" if len(seeds) else L[0]
        if len(seeds) == 0:
            L.append(f"| {name} | 0 | missing | | | | | | | |")
            passed = False
            continue
        ok = True
        cells = []
        for m in ("survival", "satisfaction"):
            d = (pl.loc[seeds, m] - wt.loc[seeds, m]).to_numpy()
            lo, hi = a1.boot_ci(d)
            ok &= hi >= 0
            k = 100 if m == "survival" else 1
            unit = "pp" if m == "survival" else ""
            cells += [f"{k * wt.loc[seeds, m].mean():.1f}{'%' if m == 'survival' else ''}",
                      f"{k * pl.loc[seeds, m].mean():.1f}{'%' if m == 'survival' else ''}",
                      f"{k * d.mean():+.1f}{unit} [{k * lo:+.1f}, {k * hi:+.1f}]"]
        passed &= ok
        ws = f"{100 * wt.loc[seeds, 'world_survival'].mean():.1f}% → {100 * pl.loc[seeds, 'world_survival'].mean():.1f}%"
        L.append(f"| {name} | {len(seeds)} | " + " | ".join(cells) + f" | {ws} | {'**pass**' if ok else '**FAIL**'} |")
    L += ["", f"Gate: **{'PASSED' if passed else 'FAILED'}**.", ""]
    a1.OUT.mkdir(parents=True, exist_ok=True)
    (a1.OUT / f"{NAME}.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
