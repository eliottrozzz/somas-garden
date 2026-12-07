#!/usr/bin/env python3
"""Group 4 lab: Dicty v8 = v6.1 + Soong's Dialists v7 (DECISIONS.md, 2026-12-07).

    python experiments/group4/analysis/v8.py

Reads   results/bench-v7/s{101,121,141}/   Soong's v7 (s-v7), its leave-one-out strains and v5 (s-v5), run from a
                                           switched copy of v7 on the 4632f8e harness (see ../bench/README.md)
        results/gate-v5, gate-s121-v5      v5 (wt), seeds 101-140      results/gate-v61, gate-s121-v61  v6.1 (plastic)
        results/choice-v8/                 v8, v8-msy, v8-noforage on training seeds 1-20 (the choice rule)
        results/gate-v8/s{101,121,141}/    v8 and v8-nokin (and v61 on 141-160)
        results/grid-v8, grid-v8-s111      v8 over the blight x growth grid, both populations, beside grid-v1 and grid-v6
Writes  results/analysis/v8.md, results/figs/f2c_niche_v8.png

Mixed population throughout: our 50 Dictys among 50 each of Wardens, Locusts, Envoys, Barons and Sunchasers.
Differences are paired by seed with 95% percentile bootstrap CIs (analyse.boot_ci).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

import analyse as a1

R = a1.RESULTS
WORLDS = {(0.04, 40): "default (4%, growth 40)", (0.05, 35): "harsh (5%, growth 35)"}
CHOICE_WORLDS = [(0.04, 30), (0.04, 40), (0.08, 30), (0.08, 40), (0.05, 35)]


def load(*grids) -> pd.DataFrame:
    a1.GRIDS = [R / g for g in grids]
    w = a1.load_worlds()
    return w[w["pop"] == "mixed"]


def strain(w, genotype, blight, growth):
    x = w[(w.genotype == genotype) & np.isclose(w.blight, blight) & (w.growth == growth)]
    return x.set_index("seed").sort_index()


def diff(a, b, metric):
    seeds = a.index.intersection(b.index)
    k = 100 if metric != "satisfaction" else 1
    d = (a.loc[seeds, metric] - b.loc[seeds, metric]).to_numpy() * k
    lo, hi = a1.boot_ci(d)
    return d.mean(), lo, hi, len(seeds)


def fmt(t, unit=""):
    m, lo, hi, _ = t
    return f"{m:+.1f}{unit} [{lo:+.1f}, {hi:+.1f}]"


def figure_f2c(means):
    """F2b's niche map with v8 in place of v6: where v8 keeps 90% monthly survival, against SOLO and v5."""
    import analyse_v6 as a6
    from matplotlib.patches import FancyBboxPatch, Patch
    plt = a6.plt
    classes = dict(a6.NICHE6)
    classes["v8"] = (a6.NICHE6["v6"][0], a6.NICHE6["v6"][1], "Habitable only with v8 (v8 ≥ 90% > v5)")
    classes["lost"] = (a6.NICHE6["lost"][0], a6.NICHE6["lost"][1], "Lost by v8 (v5 ≥ 90% > v8)")
    classes["wt"] = (a6.NICHE6["wt"][0], a6.NICHE6["wt"][1], "Habitable by organising (v5 ≥ 90%)")
    del classes["v6"]
    blights = sorted(means.index.get_level_values("blight").unique())
    growths = sorted(means.index.get_level_values("growth").unique())
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.0))
    used = set()
    for ax, pop in zip(axes, a1.POPS):
        for i, g in enumerate(growths):
            for j, b in enumerate(blights):
                solo, wt, v8 = (means.get((pop, k, b, g), np.nan) for k in ("solo", "wt", "v8"))
                k = a6.niche6(solo, wt, v8)
                k = "v8" if k == "v6" else k
                used.add(k)
                fill, ink, _ = classes[k]
                ax.add_patch(FancyBboxPatch((j - 0.45, i - 0.45), 0.9, 0.9, boxstyle="round,pad=0,rounding_size=0.08",
                                            facecolor=fill, edgecolor="none"))
                ax.text(j, i, f"{100 * v8:.0f}" + ("*" if (b, g) == a6.DEFAULT else ""), ha="center", va="center",
                        fontsize=8, color=ink)
        ax.set_xlim(-0.55, len(blights) - 0.45)
        ax.set_ylim(-0.55, len(growths) - 0.45)
        ax.set_aspect("equal")
        ax.set_xticks(range(len(blights)), [f"{100 * b:.0f}" for b in blights])
        ax.set_yticks(range(len(growths)), [str(g) for g in growths])
        for side in ax.spines.values():
            side.set_visible(False)
        ax.set_xlabel("Blight chance per plot per day (%)")
        ax.set_ylabel("Daily regrowth (%)")
        ax.set_title(a1.POP_LABEL[pop], loc="left", fontsize=10, color=a1.INK, pad=6)
    order = [k for k in classes if k in used]
    fig.legend(handles=[Patch(facecolor=classes[k][0], label=classes[k][2]) for k in order], loc="lower left",
               bbox_to_anchor=(0.06, -0.1), ncol=2, frameon=False, fontsize=9, labelcolor=a1.INK)
    fig.suptitle("F2c. The niche with v8: where each strain keeps 90% monthly survival", x=0.06, ha="left",
                 y=1.03, fontsize=12, color=a1.INK)
    fig.text(0.06, 0.94, "Number in each cell: v8's mean monthly survival (%), held-out seeds. * = default world.",
             fontsize=9, color=a1.INK2)
    fig.subplots_adjust(top=0.84, wspace=0.12, bottom=0.12)
    return a1.save(fig, "f2c_niche_v8.png")


def main():
    L = ["# Dicty v8: v6.1 plus Soong's Dialists v7", "",
         "Mixed worlds (50 of us among 250 built-in agents). Differences paired by seed, 95% bootstrap CI. "
         "Survival in percentage points, satisfaction in points per month.", ""]

    # 1. Soong's v7 and where its gain comes from (bench, seeds 101-140)
    bench = load("bench-v7/s101", "bench-v7/s121")
    old = load("gate-v5", "gate-s121-v5", "gate-v61", "gate-s121-v61")
    L += ["## 1. Soong's v7 against v5 and v6.1, and each change's share (seeds 101–140)", "",
          "| World | v7 − v5 survival | v7 − v6.1 survival | v7 − v6.1 satisfaction |", "|---|---|---|---|"]
    for (b, g), name in WORLDS.items():
        v7 = strain(bench, "s-v7", b, g)
        L.append(f"| {name} | {fmt(diff(v7, strain(old, 'wt', b, g), 'survival'), ' pp')} | "
                 f"{fmt(diff(v7, strain(old, 'plastic', b, g), 'survival'), ' pp')} | "
                 f"{fmt(diff(v7, strain(old, 'plastic', b, g), 'satisfaction'))} |")
    L += ["", "Each change's contribution inside v7 (v7 minus v7 without it):", "",
          "| Change | default survival | default satisfaction | harsh survival | harsh satisfaction |", "|---|---|---|---|---|"]
    for g, what in (("s-noself", "stand for Trade (kin)"), ("s-noharv", "always take the regrowth share (forage)"),
                    ("s-noearly", "quota trigger 70% → 85%"), ("s-noapp", "appetite 0.5 → 0.8"),
                    ("s-novote", "vote Yes 10% → 30%"), ("s-noaid", "exact blight aid"),
                    ("s-noloose", "vote no on loose quotas")):
        cells = []
        for (b, gr) in WORLDS:
            v7, x = strain(bench, "s-v7", b, gr), strain(bench, g, b, gr)
            cells += [fmt(diff(v7, x, "survival"), " pp"), fmt(diff(v7, x, "satisfaction"))]
        L.append(f"| {what} | " + " | ".join(cells) + " |")
    L += ["", "Why kin matters (means per world, seeds 101–140):", "",
          "| World | strain | blight rescued | plots lost | our share of relief gifts |", "|---|---|---|---|---|"]
    for (b, g), name in WORLDS.items():
        for gt, label in (("s-noself", "v7 without kin"), ("s-v7", "v7")):
            frames = [pd.read_csv(R / f"bench-v7/s{s}/mixed/{gt}/b{b}_g{g}.events.csv") for s in (101, 121)]
            e = pd.concat(frames)
            L.append(f"| {name} | {label} | {100 * e.blight_rescued.sum() / e.blight.sum():.1f}% | "
                     f"{e.plot_failed.mean():.1f} | {100 * e.our_gift.sum() / e.gift.sum():.0f}% |")

    # 2. The choice rule on training seeds
    ch = load("choice-v8")
    L += ["", "## 2. Choice rule: forage and the 85% trigger (training seeds 1–20)", "",
          "| World | 85% − MSY survival | 85% − MSY satisfaction | forage survival | forage satisfaction |", "|---|---|---|---|---|"]
    keep = {"psfLevel 0.85": [True, []], "forage": [True, []]}
    for b, g in CHOICE_WORLDS:
        v8 = strain(ch, "v8", b, g)
        cells = []
        for key, other in (("psfLevel 0.85", "v8-msy"), ("forage", "v8-noforage")):
            s, sat = diff(v8, strain(ch, other, b, g), "survival"), diff(v8, strain(ch, other, b, g), "satisfaction")
            keep[key][0] &= s[2] >= 0
            keep[key][1].append(sat[0])
            cells += [fmt(s, " pp"), fmt(sat)]
        L.append(f"| {int(b * 100)}%, growth {g} | " + " | ".join(cells) + " |")
    L.append("")
    for key, (ok, sats) in keep.items():
        verdict = ok and np.mean(sats) > 0
        L.append(f"- **{key}: {'keep' if verdict else 'drop'}** (survival CI below 0 in no world: {ok}; "
                 f"mean satisfaction effect {np.mean(sats):+.2f})")

    # 3. The gate: v8 against v7 on fresh seeds 141-160, plus 101-140
    g8 = load("gate-v8/s101", "gate-v8/s121", "gate-v8/s141")
    b7 = load("bench-v7/s101", "bench-v7/s121", "bench-v7/s141")
    L += ["", "## 3. Gate: v8 against v7, the upstream submission", "",
          "| World | seeds | v7 survival | v8 survival | Δ survival | v7 satisfaction | v8 satisfaction | Δ satisfaction | gate |",
          "|---|---|---|---|---|---|---|---|---|"]
    passed = True
    for lo_s, hi_s in ((141, 160), (101, 140)):
        for (b, g), name in WORLDS.items():
            v8 = strain(g8, "v8", b, g).loc[lo_s:hi_s]
            v7 = strain(b7, "s-v7", b, g).loc[lo_s:hi_s]
            s, sat = diff(v8, v7, "survival"), diff(v8, v7, "satisfaction")
            ok = s[2] >= 0 and sat[2] >= 0
            if lo_s == 141:
                passed &= ok
            L.append(f"| {name} | {lo_s}–{hi_s} ({s[3]}) | {100 * v7.survival.mean():.1f}% | {100 * v8.survival.mean():.1f}% | "
                     f"{fmt(s, ' pp')} | {v7.satisfaction.mean():.1f} | {v8.satisfaction.mean():.1f} | {fmt(sat)} | "
                     f"{('**pass**' if ok else '**FAIL**') if lo_s == 141 else ('pass' if ok else 'fail')} |")
    L += ["", f"Gate (seeds 141–160 decide): **{'PASSED' if passed else 'FAILED'}**.", ""]

    # 4. Kin inside Dicty, and every version side by side (seeds 101-140)
    L += ["## 4. Every version, seeds 101–140", "",
          "| World | v5 | v6.1 | v7 (Soong) | v8 without kin | v8 | kin inside v8 |", "|---|---|---|---|---|---|---|"]
    for (b, g), name in WORLDS.items():
        rows = [strain(old, "wt", b, g), strain(old, "plastic", b, g), strain(bench, "s-v7", b, g),
                strain(g8, "v8-nokin", b, g).loc[101:140], strain(g8, "v8", b, g).loc[101:140]]
        cells = [f"{100 * x.survival.mean():.1f}% / {x.satisfaction.mean():.1f}" for x in rows]
        L.append(f"| {name} | " + " | ".join(cells) + f" | {fmt(diff(rows[4], rows[3], 'survival'), ' pp')} |")
    L += ["", "Cells: our survival / satisfaction.", ""]

    # 5. The habitable niche over the grid (held-out seeds 101-110, growth 40 row 101-120)
    a1.GRIDS = [R / d for d in ("grid-v1", "grid-v1-s111", "grid-v6", "grid-v6-s111", "grid-v8", "grid-v8-s111")]
    grid = a1.load_worlds()
    grid = grid[grid.genotype.isin(["solo", "wt", "plastic", "v8"])]
    means = grid.groupby(["pop", "genotype", "blight", "growth"]).survival.mean()
    L += ["## 5. Habitable niche: cells of 40 where mean monthly survival ≥ τ", "",
          "| Population | τ | SOLO | v5 | v6 | v8 | edge at growth 40, v5 → v8 |", "|---|---|---|---|---|---|---|"]
    for pop in a1.POPS:
        for tau in a1.TAUS:
            n = {g: int((means.loc[pop, g] >= tau).sum()) for g in ("solo", "wt", "plastic", "v8")}
            edge = {}
            for g in ("wt", "v8"):
                row = means.loc[pop, g].xs(40, level="growth").sort_index()
                ok = row[row >= tau]
                edge[g] = f"{100 * ok.index.max():.0f}%" if len(ok) else "none"
            L.append(f"| {pop} | {tau:.2f} | {n['solo']} | {n['wt']} | {n['plastic']} | {n['v8']} | "
                     f"{edge['wt']} → {edge['v8']} |")
    L += ["", f"Figure: `results/figs/{figure_f2c(means).name}`.", ""]
    a1.OUT.mkdir(parents=True, exist_ok=True)
    (a1.OUT / "v8.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the tables use − and →; a Windows console would refuse them
    main()
