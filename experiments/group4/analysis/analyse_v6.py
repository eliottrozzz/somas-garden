#!/usr/bin/env python3
"""Group 4 lab, plan task 3.3: test H3 (plasticity) on held-out seeds and draw F4.

Run with the lab venv after analyse.py's inputs exist:

    python experiments/group4/analysis/analyse_v6.py

Reads   results/grid-v1/, grid-v1-s111/  WT and SOLO (Dicty v5), seeds 101-110 (+111-120 at growth 40)
        results/grid-v6/, grid-v6-s111/  PLASTIC, ORACLE, FIXED and SPLIT- (Dicty v6), same seeds,
                                         with per-month logs (*.monthly.csv)
        results/belief/                  the plan's 3.1 check at 4% and 12% blight (optional)
Writes  results/analysis/v6_worlds.csv, v6_cells.csv, h3.md
        results/figs/f4_plastic.png, f4b_learning.png, f2b_niche_v6.png

The H3 rule was fixed before any held-out run (DECISIONS.md, 2026-12-05): per cell, PLASTIC - WT paired by
seed; a cell is a win/loss on survival if its 95% bootstrap CI excludes zero, otherwise on satisfaction,
otherwise a tie. H3 holds if the default cell (4%, growth 40) is not a loss and PLASTIC wins at least 20 of
the 39 off-default cells. Clonal is primary.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse as a1  # noqa: E402  (shared loading, statistics and style)

RESULTS, OUT, FIGS, LAB = a1.RESULTS, a1.OUT, a1.FIGS, a1.LAB
a1.GRIDS = [RESULTS / d for d in ("grid-v1", "grid-v1-s111", "grid-v6", "grid-v6-s111")]
V6 = ["plastic", "oracle", "fixed", "ko-split"]
KEEP = ["wt", "solo"] + V6
LABEL = {"wt": "WT (v5)", "solo": "SOLO", "plastic": "PLASTIC (v6)", "oracle": "ORACLE", "fixed": "FIXED",
         "ko-split": "SPLIT−"}
DEFAULT = (0.04, 40)
CONTRASTS = {  # name -> (a, b): a - b
    "plastic-wt": ("plastic", "wt"),
    "oracle-wt": ("oracle", "wt"),
    "fixed-wt": ("fixed", "wt"),
    "plastic-fixed": ("plastic", "fixed"),
    "oracle-plastic": ("oracle", "plastic"),
    "plastic-solo": ("plastic", "solo"),
    "plastic-ko-split": ("plastic", "ko-split"),
}
INK, INK2, AXIS, SURFACE = a1.INK, a1.INK2, a1.AXIS, a1.SURFACE
STRAIN_COLOUR = {"plastic": "#1b64be", "oracle": "#0b0b0b", "fixed": "#f47230", "wt": "#999999"}
VERDICT_COLOUR = {"win": "#1b64be", "loss": "#b9262a", "tie": "#efefef"}


def load() -> pd.DataFrame:
    w = a1.load_worlds()
    return w[w.genotype.isin(KEEP)].copy()


def cells_table(worlds: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for metric in ("survival", "satisfaction", "world_survival", "rescue_rate"):
        wide = a1.paired(worlds, metric)
        series = {g: wide[g] for g in KEEP if g in wide}
        series |= {name: wide[a] - wide[b] for name, (a, b) in CONTRASTS.items() if a in wide and b in wide}
        for name, s in series.items():
            for (pop, blight, growth), x in s.groupby(level=["pop", "blight", "growth"]):
                x = x.dropna()
                if len(x) == 0:
                    continue
                lo, hi = a1.boot_ci(x)
                rows.append({"metric": metric, "contrast": name, "pop": pop, "blight": blight, "growth": growth,
                             "n": len(x), "mean": x.mean(), "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def classify(cells: pd.DataFrame, contrast: str) -> pd.DataFrame:
    """Win / loss / tie per (pop, blight, growth) by the pre-registered rule."""
    s = cells[cells.contrast == contrast].set_index(["metric", "pop", "blight", "growth"])
    out = []
    for (pop, blight, growth), _ in s.xs("survival").groupby(level=[0, 1, 2]):
        sv, st = s.loc[("survival", pop, blight, growth)], s.loc[("satisfaction", pop, blight, growth)]
        verdict, on = "tie", ""
        for metric, r in (("survival", sv), ("satisfaction", st)):
            if r.ci_lo > 0 or r.ci_hi < 0:
                verdict, on = ("win" if r["mean"] > 0 else "loss"), metric
                break
        out.append({"pop": pop, "blight": blight, "growth": growth, "verdict": verdict, "on": on,
                    "d_survival": sv["mean"], "surv_lo": sv.ci_lo, "surv_hi": sv.ci_hi,
                    "d_satisfaction": st["mean"], "sat_lo": st.ci_lo, "sat_hi": st.ci_hi, "n": int(sv.n)})
    return pd.DataFrame(out)


def h3(verdicts: pd.DataFrame, pop: str) -> dict:
    v = verdicts[verdicts["pop"] == pop]
    default = v[(v.blight == DEFAULT[0]) & (v.growth == DEFAULT[1])].iloc[0]
    off = v[~((v.blight == DEFAULT[0]) & (v.growth == DEFAULT[1]))]
    counts = off.verdict.value_counts().reindex(["win", "loss", "tie"], fill_value=0)
    return {"pop": pop, "default": default.verdict, "default_on": default.on, "wins": int(counts.win),
            "losses": int(counts.loss), "ties": int(counts.tie), "off_cells": len(off),
            "H3": bool(default.verdict != "loss" and counts.win >= (len(off) // 2 + 1))}


def load_monthly(dirs) -> pd.DataFrame:
    frames = []
    for d in dirs:
        for f in sorted(Path(d).glob("*/*/b*_g*.monthly.csv")):
            m = pd.read_csv(f)
            m["pop"], m["genotype"] = f.parent.parent.name, f.parent.name
            frames.append(m)
    if not frames:
        return pd.DataFrame()
    m = pd.concat(frames, ignore_index=True)
    m["blight"] = m.blightChance.round(2)
    m["growth"] = m.dailyGrowthPercent
    m["survival"] = 1 - m.our_exclusions / m.our_agents
    return m


# ---------------------------------------------------------------- figures


def heat(ax, values: pd.Series, ci: pd.DataFrame, blights, growths, vmax, fmt, star=DEFAULT):
    for i, g in enumerate(growths):
        for j, b in enumerate(blights):
            v = values.get((b, g), np.nan)
            lo, hi = ci.loc[(b, g)] if (b, g) in ci.index else (np.nan, np.nan)
            fill = a1.DIVERGING(0.5 + 0.5 * np.clip(v / vmax, -1, 1)) if np.isfinite(v) else "#ffffff"
            ax.add_patch(FancyBboxPatch((j - 0.45, i - 0.45), 0.9, 0.9, boxstyle="round,pad=0,rounding_size=0.08",
                                        facecolor=fill, edgecolor="none"))
            text = fmt(v) if (lo > 0 or hi < 0) else ""
            if (b, g) == star:
                text += "*"
            ink = "#ffffff" if abs(v) > 0.45 * vmax else "#0b0b0b"
            ax.text(j, i, text, ha="center", va="center", fontsize=7.5, color=ink)
    ax.set_xlim(-0.55, len(blights) - 0.45)
    ax.set_ylim(-0.55, len(growths) - 0.45)
    ax.set_aspect("equal")
    ax.set_xticks(range(len(blights)), [f"{100 * b:.0f}" for b in blights])
    ax.set_yticks(range(len(growths)), [str(g) for g in growths])
    for side in ax.spines.values():
        side.set_visible(False)


def figure_f4(cells: pd.DataFrame, verdicts: pd.DataFrame, tests: list[dict]) -> Path:
    s = cells[cells.contrast == "plastic-wt"]
    blights, growths = sorted(s.blight.unique()), sorted(s.growth.unique())
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.4))
    panels = [("survival", "Survival, percentage points", 100, lambda v: f"{v:+.0f}" if abs(v) >= 1 else f"{v:+.1f}"),
              ("satisfaction", "Satisfaction, points per month", 1, lambda v: f"{v:+.0f}")]
    for r, (metric, title, scale, fmt) in enumerate(panels):
        m = s[s.metric == metric]
        vmax = np.ceil(scale * m["mean"].abs().max() / 10) * 10 or 10
        for c, pop in enumerate(a1.POPS):
            x = m[m["pop"] == pop].set_index(["blight", "growth"])
            ax = axes[r, c]
            heat(ax, scale * x["mean"], scale * x[["ci_lo", "ci_hi"]], blights, growths, vmax, fmt)
            t = next(t for t in tests if t["pop"] == pop)
            if r == 0:
                ax.set_title(f"{a1.POP_LABEL[pop]}\n{t['wins']} wins, {t['losses']} losses, {t['ties']} ties off-default",
                             loc="left", fontsize=10, color=INK, pad=6)
            ax.set_ylabel(f"{title}\nDaily regrowth (%)" if c == 0 else "")
            if r == 1:
                ax.set_xlabel("Blight chance per plot per day (%)")
    fig.suptitle("F4. The plastic amoeba against the hand-tuned one: PLASTIC (v6) minus WT (v5)", x=0.06, ha="left",
                 y=1.0, fontsize=12, color=INK)
    fig.text(0.06, 0.955, "Held-out seeds, paired. Numbers only where the 95% bootstrap CI excludes zero; blue = v6 better. "
             "* = default world. A cell's verdict is survival first, then satisfaction.", fontsize=9, color=INK2)
    fig.subplots_adjust(top=0.86, hspace=0.25, wspace=0.08)
    return a1.save(fig, "f4_plastic.png")


def figure_f4b(monthly: pd.DataFrame, belief: pd.DataFrame) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    ax = axes[0]
    a1.style_axes(ax)
    m = monthly[(monthly.genotype == "plastic") & (monthly["pop"] == "clonal") & (monthly.growth == 40)]
    shades = plt.cm.Blues(np.linspace(0.35, 0.95, m.blight.nunique()))
    for colour, (b, x) in zip(shades, m.groupby("blight")):
        g = x.groupby("month").belief
        mean, lo, hi = g.mean(), g.quantile(0.05), g.quantile(0.95)
        ax.fill_between(mean.index, 100 * lo, 100 * hi, color=colour, alpha=0.15, linewidth=0)
        ax.plot(mean.index, 100 * mean, color=colour, linewidth=1.6)
        ax.axhline(100 * b, color=colour, linewidth=0.8, linestyle=(0, (3, 3)))
        ax.annotate(f"{100 * b:.0f}%", (12, 100 * mean.iloc[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=8, color=INK2)
    ax.axhline(4, color=AXIS, linewidth=0)  # keep the prior in view
    ax.set_xticks(range(1, 13))
    ax.set_xlabel("Month")
    ax.set_title("What PLASTIC believes the blight rate is (%)", loc="left", fontsize=10, color=INK, pad=8)
    ax.text(0.02, 0.97, "Solid: mean belief at month end (band: 5–95% of seeds).\nDashed: the true rate. Prior: 4%.",
            transform=ax.transAxes, va="top", fontsize=8, color=INK2)

    ax = axes[1]
    a1.style_axes(ax)
    harsh = 0.14
    x = monthly[(monthly["pop"] == "clonal") & (monthly.growth == 40) & (monthly.blight == harsh)]
    for g in ("oracle", "plastic", "fixed"):
        y = x[x.genotype == g].groupby("month").survival.mean()
        if y.empty:
            continue
        ax.plot(y.index, 100 * y, color=STRAIN_COLOUR[g], linewidth=1.6, marker="o", markersize=4,
                markeredgecolor=SURFACE, label=LABEL[g])
    ax.set_xticks(range(1, 13))
    ax.set_xlabel("Month")
    ax.set_title(f"Monthly survival at {100 * harsh:.0f}% blight, clonal (%)", loc="left", fontsize=10, color=INK, pad=8)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle("F4b. Learning: the belief converges within months, and behaviour follows it", x=0.06, ha="left",
                 y=1.03, fontsize=12, color=INK)
    fig.subplots_adjust(top=0.82, wspace=0.18)
    return a1.save(fig, "f4b_learning.png")


NICHE6 = {
    "solo": ("#84b9f3", "#0b0b0b", "Habitable without organising (SOLO ≥ 90%)"),
    "wt": ("#1b64be", "#ffffff", "Habitable by organising (WT ≥ 90%)"),
    "v6": ("#0e3d7e", "#ffffff", "Habitable only with v6 (PLASTIC ≥ 90% > WT)"),
    "lost": ("#f47230", "#0b0b0b", "Lost by v6 (WT ≥ 90% > PLASTIC)"),
    "none": ("#efefef", "#0b0b0b", "Uninhabitable (< 90%)"),
}


def niche6(solo, wt, v6, tau=a1.TAU):
    if solo >= tau and v6 >= tau:
        return "solo"
    if wt >= tau and v6 >= tau:
        return "wt"
    if v6 >= tau:
        return "v6"
    if wt >= tau:
        return "lost"
    return "none"


def figure_f2b(cells: pd.DataFrame) -> Path:
    s = cells[(cells.metric == "survival") & cells.contrast.isin(["solo", "wt", "plastic"])]
    blights, growths = sorted(s.blight.unique()), sorted(s.growth.unique())
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.0))
    used = set()
    for ax, pop in zip(axes, a1.POPS):
        m = s[s["pop"] == pop].set_index(["contrast", "blight", "growth"])["mean"]
        for i, g in enumerate(growths):
            for j, b in enumerate(blights):
                solo, wt, v6 = (m.get((k, b, g), np.nan) for k in ("solo", "wt", "plastic"))
                k = niche6(solo, wt, v6)
                used.add(k)
                fill, ink, _ = NICHE6[k]
                ax.add_patch(FancyBboxPatch((j - 0.45, i - 0.45), 0.9, 0.9, boxstyle="round,pad=0,rounding_size=0.08",
                                            facecolor=fill, edgecolor="none"))
                label = f"{100 * v6:.0f}" + ("*" if (b, g) == DEFAULT else "")
                ax.text(j, i, label, ha="center", va="center", fontsize=8, color=ink)
        ax.set_xlim(-0.55, len(blights) - 0.45)
        ax.set_ylim(-0.55, len(growths) - 0.45)
        ax.set_aspect("equal")
        ax.set_xticks(range(len(blights)), [f"{100 * b:.0f}" for b in blights])
        ax.set_yticks(range(len(growths)), [str(g) for g in growths])
        for side in ax.spines.values():
            side.set_visible(False)
        ax.set_xlabel("Blight chance per plot per day (%)")
        ax.set_ylabel("Daily regrowth (%)")
        ax.set_title(a1.POP_LABEL[pop], loc="left", fontsize=10, color=INK, pad=6)
    order = [k for k in NICHE6 if k in used]
    fig.legend(handles=[Patch(facecolor=NICHE6[k][0], label=NICHE6[k][2]) for k in order], loc="lower left",
               bbox_to_anchor=(0.06, -0.1), ncol=2, frameon=False, fontsize=9, labelcolor=INK)
    fig.suptitle("F2b. The niche after v6: where each strain keeps 90% monthly survival", x=0.06, ha="left",
                 y=1.03, fontsize=12, color=INK)
    fig.text(0.06, 0.94, "Number in each cell: PLASTIC's mean monthly survival (%), held-out seeds. * = default world.",
             fontsize=9, color=INK2)
    fig.subplots_adjust(top=0.84, wspace=0.12, bottom=0.12)
    return a1.save(fig, "f2b_niche_v6.png")


# ---------------------------------------------------------------- report


def pp(x):
    return f"{100 * x:+.1f}"


def report(worlds, cells, verdicts, tests, monthly, belief) -> str:
    L = ["# Dicty v6: H3 (generated by `analysis/analyse_v6.py`; do not edit)", ""]
    n = worlds.groupby(["genotype"]).size()
    L.append("Worlds per strain: " + ", ".join(f"{LABEL[g]} {n.get(g, 0)}" for g in KEEP) + ". WT and SOLO are "
             "grid-v1 (Dicty v5); the others run Dicty v6 on the same held-out seeds and engine.")
    L += ["", "## H3 by the pre-registered rule (PLASTIC − WT)", "",
          "| Population | Default cell | Off-default wins | losses | ties | H3 |", "|---|---|---|---|---|---|"]
    for t in tests:
        L.append(f"| {t['pop']} | {t['default']}{' on ' + t['default_on'] if t['default_on'] else ''} | {t['wins']} / "
                 f"{t['off_cells']} | {t['losses']} | {t['ties']} | **{'supported' if t['H3'] else 'not supported'}** |")
    L += ["", "## Every cell: PLASTIC − WT", "",
          "Survival in pp, satisfaction in points per month, 95% bootstrap CIs over seeds.", "",
          "| Pop | Blight | Growth | n | Δ survival [CI] | Δ satisfaction [CI] | Verdict |", "|---|---|---|---|---|---|---|"]
    for r in verdicts.sort_values(["pop", "growth", "blight"]).itertuples():
        L.append(f"| {r.pop} | {100 * r.blight:.0f}% | {r.growth} | {r.n} | {pp(r.d_survival)} [{pp(r.surv_lo)}, "
                 f"{pp(r.surv_hi)}] | {r.d_satisfaction:+.1f} [{r.sat_lo:+.1f}, {r.sat_hi:+.1f}] | {r.verdict}"
                 f"{' (' + r.on + ')' if r.on else ''} |")
    L += ["", "## Decomposition at growth 40 (survival, pp; mean [CI])", "",
          "| Pop | Blight | PLASTIC − WT | FIXED − WT | PLASTIC − FIXED (learning) | ORACLE − PLASTIC (cost of learning) | PLASTIC − SPLIT− (relief plan) |",
          "|---|---|---|---|---|---|---|"]
    s = cells[(cells.metric == "survival") & (cells.growth == 40)].set_index(["contrast", "pop", "blight"])
    for pop in a1.POPS:
        for b in sorted(cells.blight.unique()):
            row = [pop, f"{100 * b:.0f}%"]
            for c in ("plastic-wt", "fixed-wt", "plastic-fixed", "oracle-plastic", "plastic-ko-split"):
                if (c, pop, b) in s.index:
                    r = s.loc[(c, pop, b)]
                    row.append(f"{pp(r['mean'])} [{pp(r.ci_lo)}, {pp(r.ci_hi)}]")
                else:
                    row.append("")
            L.append("| " + " | ".join(row) + " |")
    L += ["", "## Habitable niche (mean monthly survival ≥ τ), cells out of 40", "",
          "| Population | τ | SOLO | WT | PLASTIC | ORACLE | FIXED | WT boundary @g40 | PLASTIC boundary @g40 |",
          "|---|---|---|---|---|---|---|---|---|"]
    sv = cells[(cells.metric == "survival") & cells.contrast.isin(["solo", "wt", "plastic", "oracle", "fixed"])]
    for pop in a1.POPS:
        for tau in a1.TAUS:
            x = sv[sv["pop"] == pop]
            counts = {g: int((x[x.contrast == g]["mean"] >= tau).sum()) for g in ["solo", "wt", "plastic", "oracle", "fixed"]}
            bound = {}
            for g in ("wt", "plastic"):
                y = x[(x.contrast == g) & (x.growth == 40)].set_index("blight").sort_index()["mean"]
                bnd = None
                for b, v in y.items():
                    if v < tau:
                        break
                    bnd = b
                bound[g] = "none" if bnd is None else f"{100 * bnd:.0f}%"
            L.append(f"| {pop} | {tau:.2f} | {counts['solo']} | {counts['wt']} | {counts['plastic']} | {counts['oracle']} | "
                     f"{counts['fixed']} | {bound['wt']} | {bound['plastic']} |")
    if not monthly.empty:
        L += ["", "## Sensing: the belief at the end of month 12 (PLASTIC, clonal, growth 40)", "",
              "| True blight | mean belief | 5% | 95% | mean abs error (pp) |", "|---|---|---|---|---|"]
        m = monthly[(monthly.genotype == "plastic") & (monthly["pop"] == "clonal") & (monthly.growth == 40) & (monthly.month == 12)]
        for b, x in m.groupby("blight"):
            L.append(f"| {100 * b:.0f}% | {100 * x.belief.mean():.2f}% | {100 * x.belief.quantile(.05):.2f}% | "
                     f"{100 * x.belief.quantile(.95):.2f}% | {100 * (x.belief - b).abs().mean():.2f} |")
    if not belief.empty:
        L += ["", "## Plan task 3.1 check: belief after 12 months at 4% and 12% blight (training seeds, growth 40)", "",
              "| Pop | True blight | seeds | mean belief | worst seed | all within ±1 pp |", "|---|---|---|---|---|---|"]
        m = belief[belief.month == 12]
        for (pop, b), x in m.groupby(["pop", "blight"]):
            err = (x.belief - b).abs()
            L.append(f"| {pop} | {100 * b:.0f}% | {len(x)} | {100 * x.belief.mean():.2f}% | {100 * x.belief.iloc[err.argmax()]:.2f}% | "
                     f"{'yes' if (err <= 0.01).all() else 'no'} |")
    return "\n".join(L) + "\n"


def main():
    worlds = load()
    if worlds[worlds.genotype.isin(V6)].empty:
        raise SystemExit("no v6 results under results/grid-v6: run the sweeps first")
    OUT.mkdir(parents=True, exist_ok=True)
    worlds.sort_values(["pop", "genotype", "growth", "blight", "seed"]).to_csv(OUT / "v6_worlds.csv", index=False)
    cells = cells_table(worlds)
    cells.to_csv(OUT / "v6_cells.csv", index=False)
    verdicts = classify(cells, "plastic-wt")
    tests = [h3(verdicts, pop) for pop in a1.POPS]
    monthly = load_monthly([RESULTS / "grid-v6", RESULTS / "grid-v6-s111"])
    belief = load_monthly([RESULTS / "belief"])
    (OUT / "h3.md").write_text(report(worlds, cells, verdicts, tests, monthly, belief), encoding="utf-8")
    figs = [figure_f4(cells, verdicts, tests), figure_f2b(cells)]
    if not monthly.empty:
        figs.append(figure_f4b(monthly, belief))
    for t in tests:
        print(f"{t['pop']:6} default {t['default']:4}  off-default {t['wins']}W {t['losses']}L {t['ties']}T "
              f"-> H3 {'supported' if t['H3'] else 'NOT supported'}")
    for path in [OUT / "v6_worlds.csv", OUT / "v6_cells.csv", OUT / "h3.md", *figs]:
        print("wrote", path.relative_to(LAB))


if __name__ == "__main__":
    main()
