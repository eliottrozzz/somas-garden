# Group 4 lab: Dicty experiments

The lab bench for The Organisation's agent (`teams/group-4/`). It lives on the team fork's `group-4/lab` branch and is
**never PR'd upstream**: the upstream PR contains only `teams/group-4/`. The study plan is in the team's `plans/dicty-amoeba.md`;
decisions are logged in [DECISIONS.md](DECISIONS.md).

## What is here

| Path | What it is |
|---|---|
| `gen/` | Copies `teams/group-4/*.go` into package `dicty`. Every top-level `const` (a "gene") becomes a `var`, so a run can override it. |
| `dicty/` | The generated copy (`*_gen.go`, never edit) and `lab.go`, which supplies what the official runtime wraps around an agent. |
| `labsrc/` | Fingerprints the agent sources; the harness refuses to run a stale copy. |
| `cmd/dictylab/` | The harness. It accepts every flag of the official runner (`experiments/agenttest`) and writes the same CSV. |
| `analysis/analyse.py` | Plan task 2.2: tests H1/H2 by the fixed rules and draws the figures from `results/grid-v1*/` (Python venv with `requirements.txt`). |
| `analysis/fit_norm.py` | Plan task 3.2: fits v6's reaction norm (the table in `teams/group-4/sense.go`) on training seeds from `results/train-v6/`. |
| `analysis/analyse_v6.py` | Plan task 3.3: tests H3 by the fixed rule and draws F4, F4b and F2b from `results/grid-v6*/` (plus grid-v1 for WT and SOLO). |
| `analysis/gate.py` | Plan task 3.4: the submission gate, v6 vs v5 in the default and harsh mixed worlds (`results/gate-v5/`, `gate-v6/`). |
| `analysis/h4.py` | H4, aggregation vs dispersal: pilot on training seeds, then `agg-fill` vs v6.1 on held-out seeds 101–120 (`results/pilot-agg/`, `h4-agg*/`) → `results/analysis/h4.md`, F5. |
| `analysis/v8.py` | v8 = v6.1 + Soong's Dialists v7 (DECISIONS 2026-12-07): v7's leave-one-out bench, the choice on training seeds, the gate against v7 on seeds 141–160, every version side by side, and the niche → `results/analysis/v8.md`, F2c. |
| `bench/` | Soong's v7 with each of its seven changes behind a switch, and how to run it on the v5-era harness (its own README). |
| `genotypes/` | One JSON of gene overrides per strain. v5 era: `wt`, `solo`, `ko-*`. v6: `plastic`, `oracle`, `fixed`, `ko-split`, and the `tune-*` grid used by `fit_norm.py`. v6.1: `v61`; H4: `agg-fill`, `agg-centre`. v8: `v8` (the submission), `v8-msy`, `v8-noforage`, `v8-nokin`, `v8-noloose`. Every pre-v8 file sets the v8 genes off, so it still names the strain it was run as. Each file says what it is in `_about`. |
| `sweep.sh` | Runs genotypes over a blight × growth grid, one process per cell, on 3/4 of the cores. |
| `results/` | `grid-v1/` (v5 strains, seeds 101–110, every cell), `grid-v1-s111/` (seeds 111–120, growth-40 row), `train-v5/` and `train-v6/` (training seeds 1–10), `belief/` (task 3.1), `grid-v6*/` (v6 strains, held-out), `gate-v5/` and `gate-v6/` (task 3.4), `bench-v7/` (Soong's v7 and its leave-one-out strains, seeds 101–160), `choice-v8/` (training seeds 1–20), `gate-v8/` (v8 and v8-nokin, seeds 101–160), `grid-v8*/` (v8, every cell, both populations), `diag-v8/` (clonal knockouts of v8 at high blight), `check-v8/` (v6.1 rebuilt from the v8 code, = `gate-v61`), `analysis/` (generated tables, `decisions.md`, `norm_fit.md`, `h3.md`, `gate.md`), `figs/` (figures and their readings). |
| `../../pkg/society` | One lab-only engine change: `World.RawViews` skips the defensive JSON copy of each observation (see below). |

## Run it

After any change to `teams/group-4/`, regenerate first. The harness tells you if you forget.

```sh
go run ./experiments/group4/gen
go run ./experiments/group4/cmd/dictylab -agent-name WT -opponents warden,locust,envoy,baron,sunchaser \
    -agent-copies 50 -opponent-copies 50 -seed 1 -seeds 10 -output results/wt.csv -events results/wt-events.csv
```

Extra flags beyond the official runner's:

| Flag | Effect |
|---|---|
| `-genes FILE\|JSON` | Override genes, e.g. `-genes '{"stalk":0}'` or `-genes genotypes/solo.json`. Unknown names are errors. |
| `-clonal` | Every agent in the world runs our agent (the opponent teams are relabelled `<name>/1`, `<name>/2`, ...). |
| `-events FILE` | Per-world event metrics: blights, rescues, failed plots, exclusions by cause (all and ours), relief gifts and donations (all and ours), government and quota plot-days, mean field fraction. |
| `-trace FILE` | One row per plot per day (sampled at the day's first decision): residents, field stock, government, harvest order, quota, Trade rep and its store, residents' food and body, the exclusions since the previous sample, and how many residents are ours and whether the Trade rep is. For diagnosing single worlds; large for long sweeps. |
| `-monthly FILE` | One row per world per month: our agents' exclusions and mean satisfaction, the world's blights and lost plots, and the blight rate our agents believe in at the month's end (v6's `sense.go`; mean, min and max over our agents). |
| `-show-genes` | Print the gene values after overrides, then exit. |
| `-detach` | Keep the engine's JSON copy of each observation. It is slow and only exists to check that the fast default changes nothing. |

**Windows with Smart App Control:** SAC blocks freshly built Windows executables, including `go run`'s and the official
runner's `strategy.exe`. Run everything inside WSL instead, where SAC does not apply.

## Why the results can be trusted (verified 2026-12-05)

1. **Matches the official runner byte for byte.** The official runner (`go run ./cmd/agenttest`, with our agent compiled
   into a JSON worker) gave a 2-month, 300-agent world (seed 42, 50 copies each of us, Wardens, Locusts, Envoys, Barons and
   Sunchasers). `dictylab` with the same flags produced an identical CSV, both on Windows and in WSL.
2. **The fast path changes nothing.** For custom agents, the engine JSON-copies every observation, including about 3,000
   recent events, before each decision. That copy is the entire cost. `RawViews` skips it. Three harsh 12-month worlds
   (blight 0.12, growth 35, 23–42 failed plots each) gave identical results *and* event CSVs with and without `-detach`,
   taking 1.7 s against 1 min 54 s. A full 300-agent, 12-month mixed world (seed 42) was also identical: 3 s against about
   45 min. The agent must treat its view as read-only, which Dicty does.
   Re-checked for v6 (2026-12-05): a 60-agent clonal world at 12% blight and growth 35 (3 seeds, 59–65 failed plots each)
   and a 60-agent mixed world at 8% (2 seeds) gave identical results, event logs and monthly logs with and without `-detach`.
   The official runner and `dictylab` also gave byte-identical CSVs for v6 on a short mixed world (seeds 42–43, 8% blight).
3. **The event metrics add up.** In those worlds, exclusions in the event log equal the CSV's per-team exclusions (all teams
   and ours), every blight is either rescued or failed, and plot-days equal 6 plots × 360 days.
