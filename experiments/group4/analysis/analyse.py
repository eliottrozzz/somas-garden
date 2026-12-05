#!/usr/bin/env python3
"""Group 4 lab, plan task 2.2: test H1 and H2 on the held-out grid and draw F1-F3.

Run with the lab venv (pinned wheels, see ../requirements.txt), from anywhere:

    python experiments/group4/analysis/analyse.py [GRID_DIR ...]

Reads   results/grid-v1/       seeds 101-110, every cell (sweep.sh)
        results/grid-v1-s111/  seeds 111-120, the growth-40 headline row (optional)
        or only the GRID_DIRs given.
Writes  results/analysis/worlds.csv    one row per world
        results/analysis/cells.csv     per population x genotype x cell: means, premiums, 95% CIs
        results/analysis/decisions.md  H1/H2 verdicts by the rules fixed in the plan
        results/figs/f1_premium.png, f1b_resource.png, f2_niche.png, f3_genes.png

Definitions (plan section 3):
  survival      monthly survival = 1 - exclusions / (copies x months). Clonal: all 300 agents.
                Mixed: our 50 (the strain's own fitness); world_survival covers everyone. Exclusion
                is mostly plot-level (a failed plot excludes all its residents), so the two agree
                closely: organising in a mixed world is a public good.
  satisfaction  mean_score, weighted by team copies.
  premium       genotype - SOLO, paired by seed.  gene contribution: WT - knockout, paired by seed.
  CI            95% percentile bootstrap over seeds (10,000 resamples, fixed RNG seed).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch
from scipy.stats import spearmanr

LAB = Path(__file__).resolve().parent.parent
RESULTS = LAB / "results"
GRIDS = [Path(a).resolve() for a in sys.argv[1:]] or [RESULTS / "grid-v1", RESULTS / "grid-v1-s111"]
OUT = RESULTS / "analysis"
FIGS = RESULTS / "figs"

POPS = ["clonal", "mixed"]
GENOTYPES = ["wt", "solo", "ko-pacemaker", "ko-stalk", "ko-psf", "ko-sporulation"]
GENES = ["pacemaker", "stalk", "psf", "sporulation"]
GENE_LABEL = {
    "pacemaker": "pacemaker (organise)",
    "stalk": "stalk (relief)",
    "psf": "psf (quota)",
    "sporulation": "sporulation (insured appetite)",
}
HEADLINE_GROWTH = 40
HARSHEST = 0.20
PREREG_PEAK = 0.08  # the preview's peak on training seeds 1-3 (plan task 1.2), independent of these seeds
TAUS = (0.80, 0.90, 0.95)
TAU = 0.90
BOOT = 10_000
RNG_SEED = 20261205

# Reference palette from the dataviz skill (validated: see the plan's task 2.2 note).
INK, INK2, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
POP_COLOUR = {"clonal": "#257de0", "mixed": "#f47230"}
POP_LABEL = {"clonal": "Clonal (300 Dictys)", "mixed": "Mixed (50 Dictys among 250 others)"}
NICHE = {  # class -> (fill, label ink, legend text)
    "both": ("#84b9f3", "#0b0b0b", "Habitable without organising (SOLO ≥ 90%)"),
    "wt": ("#1b64be", "#ffffff", "Habitable only by organising (WT ≥ 90% > SOLO)"),
    "solo": ("#f47230", "#0b0b0b", "Habitable only without organising (SOLO ≥ 90% > WT)"),
    "none": ("#efefef", "#0b0b0b", "Uninhabitable for both (< 90%)"),
}
DIVERGING = LinearSegmentedColormap.from_list(
    "red_grey_blue",
    [
        (0.00, "#7f1416"), (0.17, "#b9262a"), (0.33, "#ec4647"), (0.45, "#f5aaa9"),
        (0.50, "#efefef"),
        (0.55, "#9dc8f7"), (0.67, "#338ced"), (0.83, "#1b64be"), (1.00, "#0e3d7e"),
    ],
)

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 9,
    "text.color": INK,
    "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 0.8,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


# ---------------------------------------------------------------- loading


def load_worlds() -> pd.DataFrame:
    rows, problems = [], []
    for grid in GRIDS:
        if not grid.exists():
            continue
        for f in sorted(grid.glob("*/*/b*_g*.csv")):
            if f.name.endswith((".events.csv", ".monthly.csv")):
                continue
            pop, genotype = f.parent.parent.name, f.parent.name
            df = pd.read_csv(f)
            ev = pd.read_csv(f.parent / f"{f.stem}.events.csv").set_index("seed")
            for seed, w in df.groupby("seed"):
                ours = w if pop == "clonal" else w[w.team == w.agent_name]
                months = int(w.months.iloc[0])
                e = ev.loc[seed]
                excl_all = int(w.exclusions.sum())
                excl_ours = int(ours.exclusions.sum())
                if e.excluded_blight + e.excluded_starved != excl_all:
                    problems.append(f"{f} seed {seed}: event exclusions != CSV exclusions")
                if e.our_excluded_blight + e.our_excluded_starved != excl_ours:
                    problems.append(f"{f} seed {seed}: our event exclusions != CSV exclusions")
                if e.blight_rescued + e.plot_failed != e.blight:
                    problems.append(f"{f} seed {seed}: blights != rescued + failed")
                rows.append({
                    "pop": pop,
                    "genotype": genotype,
                    "seed": int(seed),
                    "blight": round(float(w.blightChance.iloc[0]), 2),
                    "growth": int(w.dailyGrowthPercent.iloc[0]),
                    "copies": int(ours.team_copies.sum()),
                    "survival": 1 - excl_ours / (ours.team_copies.sum() * months),
                    "satisfaction": np.average(ours.mean_score, weights=ours.team_copies),
                    "world_survival": 1 - excl_all / (w.team_copies.sum() * months),
                    "world_satisfaction": np.average(w.mean_score, weights=w.team_copies),
                    "blights": int(e.blight),
                    "rescue_rate": e.blight_rescued / e.blight if e.blight else np.nan,
                    "plots_failed": int(e.plot_failed),
                    "excluded_blight": int(e.our_excluded_blight),
                    "excluded_starved": int(e.our_excluded_starved),
                    "our_relief_carrots": int(e.our_gift_carrots),
                    "relief_carrots": int(e.gift_carrots),
                    "gov_share": e.gov_plot_days / e.plot_days,
                    "quota_share": e.quota_plot_days / e.plot_days,
                    "field_fraction": e.mean_field_fraction,
                })
    worlds = pd.DataFrame(rows)
    if problems:
        raise SystemExit("event metrics disagree with the CSVs:\n  " + "\n  ".join(problems[:20]))
    dup = worlds.duplicated(["pop", "genotype", "blight", "growth", "seed"])
    if dup.any():
        raise SystemExit(f"{dup.sum()} duplicate worlds: check the grid directories")
    return worlds


# ---------------------------------------------------------------- statistics

_rng = np.random.default_rng(RNG_SEED)


def boot_ci(x) -> tuple[float, float]:
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return np.nan, np.nan
    m = x[_rng.integers(0, len(x), (BOOT, len(x)))].mean(axis=1)
    lo, hi = np.quantile(m, [0.025, 0.975])
    return float(lo), float(hi)


def paired(worlds: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Wide table: index (pop, blight, growth, seed), one column per genotype."""
    return worlds.pivot_table(index=["pop", "blight", "growth", "seed"], columns="genotype", values=metric)


def cells_table(worlds: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for metric in ("survival", "satisfaction", "world_survival"):
        wide = paired(worlds, metric)
        contrasts = {g: wide[g] for g in GENOTYPES}
        contrasts |= {f"{g}-solo": wide[g] - wide["solo"] for g in GENOTYPES if g != "solo"}
        contrasts |= {f"wt-ko-{gene}": wide["wt"] - wide[f"ko-{gene}"] for gene in GENES}
        for name, series in contrasts.items():
            for (pop, blight, growth), x in series.groupby(level=["pop", "blight", "growth"]):
                lo, hi = boot_ci(x)
                rows.append({"metric": metric, "contrast": name, "pop": pop, "blight": blight,
                             "growth": growth, "n": int(x.notna().sum()), "mean": x.mean(),
                             "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def cell(cells, metric, contrast, pop, growth):
    x = cells[(cells.metric == metric) & (cells.contrast == contrast) & (cells["pop"] == pop) & (cells.growth == growth)]
    return x.set_index("blight").sort_index()


def test_h1_h2(wide: pd.DataFrame, pop: str, growth: int, peak: float | None = None) -> dict:
    d = (wide["wt"] - wide["solo"]).xs((pop, growth), level=("pop", "growth")).dropna()  # index blight, seed
    means = d.groupby(level="blight").mean()
    pk = float(means.idxmax()) if peak is None else peak
    rising = d[d.index.get_level_values("blight") <= pk + 1e-9]
    if pk > 0:
        rho, p = spearmanr(rising.index.get_level_values("blight"), rising.values)
    else:
        rho, p = np.nan, np.nan
    at_peak, at_harsh = d.xs(pk, level="blight"), d.xs(HARSHEST, level="blight")
    drop = (at_peak - at_harsh).dropna()
    lo, hi = boot_ci(drop)
    # The rules presuppose an advantage to test. Where organising never pays (premium <= 0 at
    # every blight level), the literal rule can still pass on a shrinking disadvantage; report n/a.
    degenerate = bool(means.max() <= 0)
    return {
        "pop": pop, "growth": growth, "peak": pk, "peak_premium": means[pk],
        "harsh_premium": means[HARSHEST], "rho": rho, "p": p, "n_rising": len(rising),
        "H1": bool(pk > 0 and rho > 0 and p < 0.05), "degenerate": degenerate,
        "drop": drop.mean(), "drop_lo": lo, "drop_hi": hi, "n_drop": len(drop),
        "H2": bool(lo > 0),
    }


def verdict(t: dict, key: str, short: bool = False) -> str:
    if t["degenerate"]:
        return "n/a (never pays)"
    if short:
        return "yes" if t[key] else "no"
    return "supported" if t[key] else "not supported"


def habitable(cells: pd.DataFrame, tau: float) -> pd.DataFrame:
    """Per pop x genotype x growth: number of habitable cells and the contiguous boundary."""
    s = cells[(cells.metric == "survival") & cells.contrast.isin(GENOTYPES)]
    rows = []
    for (pop, g, growth), x in s.groupby(["pop", "contrast", "growth"]):
        x = x.set_index("blight").sort_index()["mean"]
        ok = x >= tau
        boundary = None
        for b, good in ok.items():
            if not good:
                break
            boundary = b
        rows.append({"pop": pop, "genotype": g, "growth": growth, "tau": tau,
                     "habitable_cells": int(ok.sum()), "boundary": boundary})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figures


def style_axes(ax, ygrid=True):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    if ygrid:
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)


def end_labels(ax, ends: dict):
    """Name each line at its right end, unless the ends are too close to read apart: then the
    legend alone carries identity (stacked or nudged labels detach from their lines)."""
    lo, hi = ax.get_ylim()
    ys = [y for _, y in ends.values()]
    if len(ys) > 1 and min(abs(a - b) for i, a in enumerate(ys) for b in ys[i + 1:]) < 0.06 * (hi - lo):
        return
    for pop, (x, y) in ends.items():
        ax.annotate(pop.capitalize(), (x, y), xytext=(9, 0), textcoords="offset points", va="center",
                    fontsize=9, color=INK)


def pct(x):
    return 100 * np.asarray(x)


def figure_f1(cells: pd.DataFrame, n_seeds: dict) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    panels = [("survival", "Survival premium, percentage points", pct),
              ("satisfaction", "Satisfaction premium, points per month", np.asarray)]
    for ax, (metric, title, scale) in zip(axes, panels):
        style_axes(ax)
        ax.axhline(0, color=AXIS, linewidth=0.8, zorder=1)
        ends = {}
        for pop in POPS:
            c = cell(cells, metric, "wt-solo", pop, HEADLINE_GROWTH)
            x, y = pct(c.index), scale(c["mean"])
            ax.fill_between(x, scale(c.ci_lo), scale(c.ci_hi), color=POP_COLOUR[pop], alpha=0.10, linewidth=0)
            ax.plot(x, y, color=POP_COLOUR[pop], linewidth=1.6, solid_capstyle="round", zorder=3)
            ax.plot(x, y, "o", markersize=6, color=POP_COLOUR[pop], markeredgecolor=SURFACE,
                    markeredgewidth=1.5, zorder=4)
            ends[pop] = (x[-1], y[-1])
            if metric == "survival":
                i = int(np.argmax(y))
                ax.annotate(f"peak +{y[i]:.0f} pp", (x[i], y[i]), xytext=(0, 9), textcoords="offset points",
                            ha="center", fontsize=8, color=INK2)
        end_labels(ax, ends)
        ax.set_title(title, loc="left", fontsize=10, color=INK, pad=8)
        ax.set_xlabel("Blight chance per plot per day (%)")
        ax.set_xticks(pct(sorted(cells.blight.unique())))
        ax.set_xlim(-0.6, 23.5)
    handles = [Line2D([], [], color=POP_COLOUR[p], marker="o", markersize=6, markeredgecolor=SURFACE,
                      linewidth=1.6, label=POP_LABEL[p]) for p in POPS]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.06, 0.9), ncol=2, frameon=False,
               fontsize=9, labelcolor=INK)
    seeds = ", ".join(f"{p} n={n_seeds[p]}" for p in POPS)
    fig.suptitle("F1. What organising buys: wild type minus the SOLO knockout, at growth 40%", x=0.06, ha="left",
                 y=1.04, fontsize=12, color=INK)
    fig.text(0.06, 0.955, f"Mean over held-out seeds ({seeds}); bands are 95% bootstrap CIs. "
             "Mixed = our 50 Dictys' own survival and satisfaction.", fontsize=9, color=INK2)
    fig.subplots_adjust(top=0.78, wspace=0.18)
    return save(fig, "f1_premium.png")


def figure_f1b(cells: pd.DataFrame, seed_note: str) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, blight in zip(axes, (0.0, 0.04)):
        style_axes(ax)
        ax.axhline(0, color=AXIS, linewidth=0.8, zorder=1)
        ends = {}
        for pop in POPS:
            c = cells[(cells.metric == "survival") & (cells.contrast == "wt-solo") & (cells["pop"] == pop) &
                      (cells.blight == blight)].set_index("growth").sort_index()
            x, y = c.index.to_numpy(), pct(c["mean"])
            ax.fill_between(x, pct(c.ci_lo), pct(c.ci_hi), color=POP_COLOUR[pop], alpha=0.10, linewidth=0)
            ax.plot(x, y, color=POP_COLOUR[pop], linewidth=1.6, zorder=3)
            ax.plot(x, y, "o", markersize=6, color=POP_COLOUR[pop], markeredgecolor=SURFACE,
                    markeredgewidth=1.5, zorder=4)
            ends[pop] = (x[-1], y[-1])
            lo = int(np.argmin(y))
            if y[lo] < -5:
                ax.annotate(f"{y[lo]:.0f} pp", (x[lo], y[lo]), xytext=(10, -9), textcoords="offset points",
                            va="center", fontsize=8, color=INK2)
        ax.autoscale_view()
        end_labels(ax, ends)
        name = "no blight" if blight == 0 else f"blight {100 * blight:.0f}% (the default)"
        ax.set_title(f"Survival premium at {name}, percentage points", loc="left", fontsize=10, color=INK, pad=8)
        ax.set_xlabel("Daily regrowth (%): lower is poorer")
        ax.set_xticks(sorted(cells.growth.unique()))
        ax.set_xlim(23.5, 48.5)
        ax.tick_params(labelleft=True)
    bottom, top = axes[0].get_ylim()  # shared y: set once, after both panels, with room under the minimum's label
    axes[0].set_ylim(bottom - 0.06 * (top - bottom), top)
    handles = [Line2D([], [], color=POP_COLOUR[p], marker="o", markersize=6, markeredgecolor=SURFACE,
                      linewidth=1.6, label=POP_LABEL[p]) for p in POPS]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.06, 0.9), ncol=2, frameon=False,
               fontsize=9, labelcolor=INK)
    fig.suptitle("F1b. Along the resource axis, organising turns from a cost into a benefit", x=0.06, ha="left",
                 y=1.04, fontsize=12, color=INK)
    fig.text(0.06, 0.955, f"Wild type minus SOLO, {seed_note}; bands are 95% bootstrap CIs. "
             "Mixed = our 50 Dictys' own survival.", fontsize=9, color=INK2)
    fig.subplots_adjust(top=0.76, wspace=0.12)
    return save(fig, "f1b_resource.png")


def niche_class(wt: float, solo: float, tau: float = TAU) -> str:
    return {(True, True): "both", (True, False): "wt", (False, True): "solo", (False, False): "none"}[
        (wt >= tau, solo >= tau)]


def figure_f2(cells: pd.DataFrame, seed_note: str) -> Path:
    s = cells[(cells.metric == "survival")]
    blights = sorted(s.blight.unique())
    growths = sorted(s.growth.unique())
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.0))
    used = set()
    for ax, pop in zip(axes, POPS):
        m = s[s["pop"] == pop].set_index(["contrast", "blight", "growth"])["mean"]
        for i, g in enumerate(growths):
            for j, b in enumerate(blights):
                wt, solo = m[("wt", b, g)], m[("solo", b, g)]
                k = niche_class(wt, solo)
                used.add(k)
                fill, ink, _ = NICHE[k]
                ax.add_patch(FancyBboxPatch((j - 0.45, i - 0.45), 0.9, 0.9, boxstyle="round,pad=0,rounding_size=0.08",
                                            facecolor=fill, edgecolor="none"))
                star = "*" if (b, g) == (0.04, 40) else ""
                label = f"{100 * wt:.0f}"
                if wt < TAU <= round(wt, 2):  # e.g. 89.97% would print as 90 in an uninhabitable cell
                    label = f"{np.floor(1000 * wt) / 10:.1f}"
                ax.text(j, i, label + star, ha="center", va="center", fontsize=8, color=ink)
        ax.set_xlim(-0.55, len(blights) - 0.45)
        ax.set_ylim(-0.55, len(growths) - 0.45)
        ax.set_aspect("equal")
        ax.set_xticks(range(len(blights)), [f"{100 * b:.0f}" for b in blights])
        ax.set_yticks(range(len(growths)), [str(g) for g in growths])
        for side in ax.spines.values():
            side.set_visible(False)
        ax.set_xlabel("Blight chance per plot per day (%)")
        ax.set_ylabel("Daily regrowth (%)")
        ax.set_title(POP_LABEL[pop], loc="left", fontsize=10, color=INK, pad=6)
    order = [k for k in NICHE if k in used]
    fig.legend(handles=[Patch(facecolor=NICHE[k][0], label=NICHE[k][2]) for k in order], loc="lower left",
               bbox_to_anchor=(0.06, -0.08), ncol=2, frameon=False, fontsize=9, labelcolor=INK)
    fig.suptitle("F2. The habitable niche: where each strain keeps 90% monthly survival", x=0.06, ha="left",
                 y=1.03, fontsize=12, color=INK)
    fig.text(0.06, 0.94, f"Number in each cell: wild type's mean monthly survival (%), {seed_note}. "
             "* marks the default world. Mixed = our 50 Dictys.", fontsize=9, color=INK2)
    fig.subplots_adjust(top=0.84, wspace=0.12, bottom=0.12)
    return save(fig, "f2_niche.png")


def figure_f3(cells: pd.DataFrame) -> Path:
    rows = ["wt-solo"] + [f"wt-ko-{g}" for g in GENES]
    labels = ["all four (WT − SOLO)"] + [GENE_LABEL[g] for g in GENES]
    s = cells[(cells.metric == "survival") & (cells.growth == HEADLINE_GROWTH)]
    blights = sorted(s.blight.unique())
    vmax = np.ceil(100 * s[s.contrast.isin(rows)]["mean"].abs().max() / 10) * 10
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, pop in zip(axes, POPS):
        m = s[s["pop"] == pop].set_index(["contrast", "blight"])
        for i, r in enumerate(rows):
            y = len(rows) - 1 - i + (0.25 if i == 0 else 0)  # small gap under the total row
            for j, b in enumerate(blights):
                v, lo, hi = (100 * m.loc[(r, b), k] for k in ("mean", "ci_lo", "ci_hi"))
                fill = DIVERGING(0.5 + 0.5 * np.clip(v / vmax, -1, 1))
                ax.add_patch(FancyBboxPatch((j - 0.45, y - 0.42), 0.9, 0.84, boxstyle="round,pad=0,rounding_size=0.08",
                                            facecolor=fill, edgecolor="none"))
                if lo > 0 or hi < 0:  # label only effects whose CI excludes zero
                    ink = "#ffffff" if abs(v) > 0.45 * vmax else "#0b0b0b"
                    ax.text(j, y, f"{v:+.0f}" if abs(v) >= 1 else f"{v:+.1f}", ha="center", va="center", fontsize=8, color=ink)
        ax.set_xlim(-0.55, len(blights) - 0.45)
        ax.set_ylim(-0.55, len(rows) - 0.2)
        ax.set_xticks(range(len(blights)), [f"{100 * b:.0f}" for b in blights])
        ticks = [len(rows) - 1 - i + (0.25 if i == 0 else 0) for i in range(len(rows))]
        ax.set_yticks(ticks, labels if pop == POPS[0] else [""] * len(rows))
        for side in ax.spines.values():
            side.set_visible(False)
        ax.set_xlabel("Blight chance per plot per day (%)")
        ax.set_title(POP_LABEL[pop], loc="left", fontsize=10, color=INK, pad=6)
    sm = plt.cm.ScalarMappable(cmap=DIVERGING, norm=plt.Normalize(-vmax, vmax))
    cax = fig.add_axes([0.62, -0.08, 0.28, 0.035])
    cb = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=8, colors=INK2)
    fig.text(0.6, -0.065, "gene hurts", ha="right", va="center", fontsize=8, color=INK2)
    fig.text(0.915, -0.065, "gene helps", ha="left", va="center", fontsize=8, color=INK2)
    fig.suptitle("F3. What each gene contributes to survival: wild type minus the knockout, growth 40%", x=0.06,
                 ha="left", y=1.04, fontsize=12, color=INK)
    fig.text(0.06, 0.95, "Percentage points of monthly survival. Numbers shown only where the 95% bootstrap CI "
             "excludes zero; blank cells are not distinguishable from no effect.", fontsize=9, color=INK2)
    fig.subplots_adjust(top=0.8, wspace=0.05, left=0.17)
    return save(fig, "f3_genes.png")


def save(fig, name: str) -> Path:
    FIGS.mkdir(parents=True, exist_ok=True)
    path = FIGS / name
    fig.savefig(path)
    plt.close(fig)
    return path


# ---------------------------------------------------------------- report


def fmt_pp(x):
    return f"{100 * x:+.1f}"


def report(worlds, cells, tests, prereg, sens, hab) -> str:
    n = worlds.groupby(["pop", "growth"]).seed.nunique().unstack()
    lines = [
        "# Grid v1: H1 and H2 (generated by `analysis/analyse.py`; do not edit)",
        "",
        f"{len(worlds)} worlds: {worlds.genotype.nunique()} genotypes × {worlds.blight.nunique()} blight levels × "
        f"{worlds.growth.nunique()} growth levels × {worlds['pop'].nunique()} populations. "
        f"Held-out seeds per cell (rows population, columns growth):",
        "",
        "| Population | " + " | ".join(f"growth {g}" for g in n.columns) + " |",
        "|---|" + "---|" * len(n.columns),
        *[f"| {pop} | " + " | ".join(str(v) for v in n.loc[pop]) + " |" for pop in n.index],
        "",
        "Survival is monthly survival of the strain's own agents. Premium = WT − SOLO in percentage points, "
        "paired by seed; CIs are 95% percentile bootstrap over seeds.",
        "",
        "## Decision rules at growth 40 (primary)",
        "",
        "| Population | Peak blight | Premium at peak | Spearman ρ over [0, peak] | p | n | H1 | "
        "Premium at 20% | Drop peak→20% [95% CI] | H2 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for t in tests:
        lines.append(
            f"| {t['pop']} | {100 * t['peak']:.0f}% | {fmt_pp(t['peak_premium'])} | {t['rho']:.2f} | {t['p']:.1g} | "
            f"{t['n_rising']} | **{verdict(t, 'H1')}** | {fmt_pp(t['harsh_premium'])} | "
            f"{fmt_pp(t['drop'])} [{fmt_pp(t['drop_lo'])}, {fmt_pp(t['drop_hi'])}] | "
            f"**{verdict(t, 'H2')}** |")
    lines += [
        "",
        f"The peak is chosen from the same seeds, which flatters H2. As a check, the same rules with the peak fixed "
        f"in advance at {100 * PREREG_PEAK:.0f}% (the preview on training seeds 1–3):",
        "",
        "| Population | ρ | p | H1 | Drop [95% CI] | H2 |",
        "|---|---|---|---|---|---|",
    ]
    for t in prereg:
        lines.append(f"| {t['pop']} | {t['rho']:.2f} | {t['p']:.1g} | {verdict(t, 'H1')} | "
                     f"{fmt_pp(t['drop'])} [{fmt_pp(t['drop_lo'])}, {fmt_pp(t['drop_hi'])}] | "
                     f"{verdict(t, 'H2')} |")
    lines += ["", "## Sensitivity: the same rules at every growth level", "",
              "| Population | Growth | Peak | Premium at peak | ρ | p | H1 | Premium at 20% | Drop [95% CI] | H2 |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for t in sens:
        rho = "n/a" if np.isnan(t["rho"]) else f"{t['rho']:.2f}"
        p = "n/a" if np.isnan(t["p"]) else f"{t['p']:.1g}"
        lines.append(f"| {t['pop']} | {t['growth']} | {100 * t['peak']:.0f}% | {fmt_pp(t['peak_premium'])} | {rho} | "
                     f"{p} | {verdict(t, 'H1', True)} | {fmt_pp(t['harsh_premium'])} | "
                     f"{fmt_pp(t['drop'])} [{fmt_pp(t['drop_lo'])}, {fmt_pp(t['drop_hi'])}] | "
                     f"{verdict(t, 'H2', True)} |")
    lines += ["", "n/a (never pays): WT − SOLO is at or below zero at every blight level, so there is no advantage "
              "whose growth could be tested; the literal rule would pass on a shrinking disadvantage.", ""]
    lines += ["## Resource stress: the premium along the growth axis", "",
              "WT − SOLO survival (pp) [95% CI] at no blight and at the default blight (4%). Negative means organising "
              "costs survival.", "",
              "| Population | Blight | " + " | ".join(f"growth {g}" for g in sorted(worlds.growth.unique())) + " |",
              "|---|---|" + "---|" * worlds.growth.nunique()]
    for pop in POPS:
        for b in (0.0, 0.04):
            c = cells[(cells.metric == "survival") & (cells.contrast == "wt-solo") & (cells["pop"] == pop) &
                      (cells.blight == b)].set_index("growth").sort_index()
            lines.append(f"| {pop} | {100 * b:.0f}% | " + " | ".join(
                f"{fmt_pp(r['mean'])} [{fmt_pp(r.ci_lo)}, {fmt_pp(r.ci_hi)}]" for _, r in c.iterrows()) + " |")
    lines += ["", "## Habitable niche (mean monthly survival ≥ τ)", "",
              "Cells habitable out of 40, and the contiguous blight boundary at growth 40 "
              "(the highest blight with every milder level habitable).", "",
              "| Population | τ | " + " | ".join(GENOTYPES) + " | WT boundary @g40 | SOLO boundary @g40 |",
              "|---|---|" + "---|" * len(GENOTYPES) + "---|---|"]
    for pop in POPS:
        for tau in TAUS:
            h = hab[(hab["pop"] == pop) & (hab.tau == tau)]
            counts = h.groupby("genotype").habitable_cells.sum()
            b = h[h.growth == HEADLINE_GROWTH].set_index("genotype").boundary

            def bnd(g):
                return "none" if pd.isna(b[g]) else f"{100 * b[g]:.0f}%"

            lines.append(f"| {pop} | {tau:.2f} | " + " | ".join(str(counts[g]) for g in GENOTYPES) +
                         f" | {bnd('wt')} | {bnd('solo')} |")
    mech = worlds[worlds.growth == HEADLINE_GROWTH].groupby(["pop", "genotype", "blight"])[
        ["survival", "rescue_rate", "excluded_blight", "excluded_starved", "gov_share", "quota_share",
         "world_survival"]].mean()
    lines += ["", "## Mechanism at growth 40 (means over seeds)", "", "```",
              mech.loc[(slice(None), ["wt", "solo", "ko-stalk", "ko-sporulation"]), :].round(3).to_string(), "```", ""]
    return "\n".join(lines)


def main():
    worlds = load_worlds()
    if worlds.empty:
        raise SystemExit(f"no results under {GRIDS[0]}")
    missing = (worlds.groupby(["pop", "blight", "growth", "seed"]).genotype.nunique() != len(GENOTYPES)).sum()
    if missing:
        raise SystemExit(f"{missing} (pop, cell, seed) combinations lack a genotype: is a sweep incomplete?")
    OUT.mkdir(parents=True, exist_ok=True)
    worlds.sort_values(["pop", "genotype", "growth", "blight", "seed"]).to_csv(OUT / "worlds.csv", index=False)
    cells = cells_table(worlds)
    cells.to_csv(OUT / "cells.csv", index=False)

    wide = paired(worlds, "survival")
    tests = [test_h1_h2(wide, pop, HEADLINE_GROWTH) for pop in POPS]
    prereg = [test_h1_h2(wide, pop, HEADLINE_GROWTH, PREREG_PEAK) for pop in POPS]
    sens = [test_h1_h2(wide, pop, g) for pop in POPS for g in sorted(worlds.growth.unique())]
    hab = pd.concat([habitable(cells, tau) for tau in TAUS])
    (OUT / "decisions.md").write_text(report(worlds, cells, tests, prereg, sens, hab), encoding="utf-8")

    n_seeds = worlds[worlds.growth == HEADLINE_GROWTH].groupby("pop").seed.nunique().to_dict()
    counts = worlds.groupby("growth").seed.nunique()
    seed_note = f"{counts.drop(HEADLINE_GROWTH).max()} held-out seeds per cell"
    if counts[HEADLINE_GROWTH] != counts.drop(HEADLINE_GROWTH).max():
        seed_note += f" ({counts[HEADLINE_GROWTH]} at growth {HEADLINE_GROWTH})"
    figs = [figure_f1(cells, n_seeds), figure_f1b(cells, seed_note), figure_f2(cells, seed_note), figure_f3(cells)]

    print(f"{len(worlds)} worlds loaded; seeds at growth {HEADLINE_GROWTH}: {n_seeds}")
    for t in tests:
        print(f"{t['pop']:6}  peak {100 * t['peak']:.0f}% ({fmt_pp(t['peak_premium'])} pp)  "
              f"rho {t['rho']:.2f} p {t['p']:.2g} -> H1 {'supported' if t['H1'] else 'NOT supported'};  "
              f"drop to 20% {fmt_pp(t['drop'])} [{fmt_pp(t['drop_lo'])}, {fmt_pp(t['drop_hi'])}] -> "
              f"H2 {'supported' if t['H2'] else 'NOT supported'}")
    for path in [OUT / "worlds.csv", OUT / "cells.csv", OUT / "decisions.md", *figs]:
        print("wrote", path.relative_to(LAB))


if __name__ == "__main__":
    main()
