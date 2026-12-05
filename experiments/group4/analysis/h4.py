#!/usr/bin/env python3
"""Group 4 lab, H4: should Dictys aggregate on the map? (plans/dicty-aggregation.md)

    python experiments/group4/analysis/h4.py

Reads   results/pilot-agg/              training seeds 1-10: v61, agg-fill, agg-centre (chooses the variant)
        results/grid-v61{,-s111}/       v6.1 (dispersal), held-out seeds 101-120, growth 40
        results/h4-agg{,-s111}/         agg-fill (aggregation), the same seeds
Writes  results/analysis/h4.md, results/figs/f5_aggregation.png

Rule (DECISIONS.md, 2026-12-05 "H4"): per (population, blight) cell, agg-fill - v61 paired by seed is a win or a loss
on survival if its 95% CI excludes 0, else on satisfaction, else a tie. H4 is supported if the mixed default cell (4%)
is a win and at most 1 of the 8 mixed cells is a loss.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import analyse as a1

DISPERSE, AGGREGATE = "v61", "agg-fill"
COLOUR = {DISPERSE: "#257de0", AGGREGATE: "#f47230"}
LABEL = {DISPERSE: "v6.1, spread over every plot", AGGREGATE: "aggregating (fill largest plots first)"}


def load(grids) -> pd.DataFrame:
    a1.GRIDS = [a1.RESULTS / g for g in grids]
    return a1.load_worlds()


def losses(grids) -> pd.DataFrame:
    """Our cells excluded per world, by cause."""
    rows = []
    for g in grids:
        for f in (a1.RESULTS / g).glob("*/*/b*_g40.events.csv"):
            d = pd.read_csv(f)
            d["pop"], d["genotype"] = f.parent.parent.name, f.parent.name
            rows.append(d)
    d = pd.concat(rows).drop(columns=["blight"]).rename(columns={"blightChance": "blight"})
    return d.groupby(["pop", "genotype", "blight"])[["our_excluded_starved", "our_excluded_blight", "plot_failed"]].mean()


def classify(w: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (pop, blight), x in w.groupby(["pop", "blight"]):
        d = x.pivot(index="seed", columns="genotype", values=["survival", "satisfaction"]).dropna()
        r = {"pop": pop, "blight": blight, "n": len(d), "verdict": "tie", "on": ""}
        for m in ("survival", "satisfaction"):
            diff = (d[m][AGGREGATE] - d[m][DISPERSE]).to_numpy()
            lo, hi = a1.boot_ci(diff)
            r |= {f"{m}_v61": d[m][DISPERSE].mean(), f"{m}_agg": d[m][AGGREGATE].mean(), f"d_{m}": diff.mean(),
                  f"{m}_lo": lo, f"{m}_hi": hi}
            if r["verdict"] == "tie" and (lo > 0 or hi < 0):
                r["verdict"], r["on"] = ("win" if diff.mean() > 0 else "loss"), m
        out.append(r)
    return pd.DataFrame(out)


def figure(w: pd.DataFrame, why: pd.DataFrame) -> Path:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), gridspec_kw={"width_ratios": [1, 1, 1.15]})
    for ax, pop in zip(axes[:2], a1.POPS):
        for g in (DISPERSE, AGGREGATE):
            x = w[(w["pop"] == pop) & (w.genotype == g)].groupby("blight").survival
            mean = x.mean() * 100
            ci = x.apply(lambda s: pd.Series(a1.boot_ci(s.to_numpy()), index=["lo", "hi"])).unstack() * 100
            ax.fill_between(mean.index * 100, ci.lo, ci.hi, color=COLOUR[g], alpha=0.18, linewidth=0)
            ax.plot(mean.index * 100, mean, color=COLOUR[g], marker="o", markersize=4, linewidth=2, label=LABEL[g])
        ax.set_title(a1.POP_LABEL[pop], loc="left", fontsize=11, color=a1.INK)
        ax.set_xlabel("daily blight chance per plot (%)")
        ax.set_ylim(0, 102)
        a1.style_axes(ax)
    axes[0].set_ylabel("monthly survival of our cells (%)")
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    ax = axes[2]
    m = why.xs("mixed", level="pop")
    blights = sorted(m.index.get_level_values("blight").unique())
    xs = np.arange(len(blights))
    for k, g in enumerate((DISPERSE, AGGREGATE)):
        s = m.xs(g, level="genotype").reindex(blights)
        left = xs + (k - 0.5) * 0.38
        ax.bar(left, s.our_excluded_starved, width=0.36, color=COLOUR[g], label=f"{'v6.1' if g == DISPERSE else 'aggregating'}: starved")
        ax.bar(left, s.our_excluded_blight, width=0.36, bottom=s.our_excluded_starved, color=COLOUR[g], alpha=0.45,
               label=f"{'v6.1' if g == DISPERSE else 'aggregating'}: plot lost to blight")
    ax.set_xticks(xs, [f"{100 * b:g}" for b in blights])
    ax.set_xlabel("daily blight chance per plot (%)")
    ax.set_ylabel("our cells excluded per world (of 600 cell-months)")
    ax.set_title("Mixed: why aggregating loses", loc="left", fontsize=11, color=a1.INK)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    a1.style_axes(ax)
    fig.suptitle("F5. H4: aggregation vs dispersal (growth 40, held-out seeds 101–120)", x=0.01, ha="left", fontsize=13,
                 color=a1.INK)
    fig.tight_layout()
    path = a1.FIGS / "f5_aggregation.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def md(df: pd.DataFrame) -> str:
    """A DataFrame as a Markdown table (no tabulate dependency)."""
    df = df.reset_index()
    cells = [[f"{x:g}" if isinstance(x, float) else str(x) for x in row] for row in df.itertuples(index=False)]
    head = [str(c) for c in df.columns]
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in cells])


def pp(x):
    return f"{100 * x:+.1f}"


def main():
    pilot = load(["pilot-agg"])
    p = pilot.groupby(["pop", "blight", "genotype"]).survival.mean().unstack() * 100
    mixed_mean = pilot[pilot["pop"] == "mixed"].groupby("genotype").survival.mean() * 100
    w = load(["grid-v61", "grid-v61-s111", "h4-agg", "h4-agg-s111"])
    w = w[(w.growth == 40) & w.genotype.isin([DISPERSE, AGGREGATE])]
    v = classify(w)
    why = losses(["grid-v61", "grid-v61-s111", "h4-agg", "h4-agg-s111"])
    mixed = v[v["pop"] == "mixed"]
    default = mixed[np.isclose(mixed.blight, 0.04)].iloc[0]
    supported = default.verdict == "win" and (mixed.verdict == "loss").sum() <= 1
    fig = figure(w, why)

    L = ["# H4: aggregation vs dispersal", "",
         "Rule fixed before any run (DECISIONS.md, 2026-12-05 \"H4\"). Aggregating = `aggregate: \"fill\"`: every Dicty ranks the",
         "plots the same way (largest first) and joins the first not yet full. Dispersal = v6.1.", "",
         "## Pilot (training seeds 1–10, growth 40): mean survival of our cells, %", "", md(p.round(1)), "",
         f"Mixed mean: {', '.join(f'{g} {s:.1f}%' for g, s in mixed_mean.items())}. By the rule, "
         f"**{mixed_mean.drop(DISPERSE).idxmax()}** goes to the held-out test.", "",
         "## Held-out test (seeds 101–120, growth 40): aggregating − v6.1", "",
         "| Pop | Blight | v6.1 survival | aggregating | Δ survival [95% CI] | Δ satisfaction [95% CI] | verdict |",
         "|---|---|---|---|---|---|---|"]
    for _, r in v.iterrows():
        L.append(f"| {r['pop']} | {100 * r.blight:g}% | {100 * r.survival_v61:.1f}% | {100 * r.survival_agg:.1f}% | "
                 f"{pp(r.d_survival)} [{pp(r.survival_lo)}, {pp(r.survival_hi)}] | "
                 f"{r.d_satisfaction:+.1f} [{r.satisfaction_lo:+.1f}, {r.satisfaction_hi:+.1f}] | {r.verdict} |")
    counts = mixed.verdict.value_counts().reindex(["win", "loss", "tie"], fill_value=0)
    L += ["", f"Mixed: default cell **{default.verdict}**; {counts.win} wins, {counts.loss} losses, {counts.tie} ties. "
          f"**H4 {'supported' if supported else 'not supported'}.**", "",
          "## Why (our cells excluded per world, mean; plots failed per world)", "",
          md(why.round(1)), "", f"Figure: `results/figs/{fig.name}`.", ""]
    out = a1.OUT / "h4.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
