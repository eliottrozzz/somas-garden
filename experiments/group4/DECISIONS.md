# Decisions: Group 4 (The Organisation)

Append-only. Each entry records what was decided, why, and what was rejected.

## 2026-12-05: Theme: our amoebae are *Dictyostelium discoideum*
- **Decided:** the agent is "Dicty", a social amoeba. It feeds alone while food lasts and aggregates into an organisation when
  starvation threatens. Stalk cells sacrifice themselves so spores survive. The team's dials become genes: entrepreneurial →
  `pacemaker`, generosity → `stalk`, restraint → `psf` (prestarvation factor), insured appetite → `sporulation`.
- **Why:** AmoeBoids are amoebae. Biology's best-known amoeba solves this game's exact dilemma, and it matches our team
  name, The Organisation.
- **Rejected:** human archetypes (tribal, evil). Other groups use them, and they explain the behaviour less well.

## 2026-12-05: Research question: the stress-gradient hypothesis
- **Decided:** "When does it pay an amoeba to stop being an individual, and can it learn when to?" H1: the advantage of
  organising grows with harshness. H2: it is hump-shaped, so organising expands the habitable niche but does not remove its
  edge. H3: a plastic agent beats the fixed one off-default.
- **Why:** it answers the brief's "conditions for a sustainable equilibrium" directly, and it tests a hypothesis that is still debated.
- **Rejected:** optimising the leaderboard. The team doesn't care about score, and that is engineering, not a question.

## 2026-12-05: Where the work lives
- **Decided:** the team fork (`eliottrozzz/somas-garden`) holds two branches. `group-4/lab` (this folder) is never PR'd. The
  agent PR to `AhHamedi/somas-garden:main` contains only `teams/group-4/`.
- **Rejected:** `AhHamedi/somas-garden` branch `review/group-4-dialists`. It is the organiser's review branch for our first
  submission (28–29 Nov). Main has already merged all of it, it is 15 commits behind main (it lacks v4 and v5), and we can't push to it.

## 2026-12-05: A native harness through `agenttest.Run` and `World.Deciders`
- **Decided:** `cmd/dictylab` passes its own `attach` to the official `agenttest.Run`, so settings, sweeps and the CSV
  are the official ones. The only difference is that our `Decide` is called in-process.
- **Rejected:** the official runner, at about 45 min per 12-month world, which makes 2,500 worlds impossible. Also
  rejected: our own run loop, which would duplicate the CSV and sweep code and could drift from it.

## 2026-12-05: Lab-only engine change `World.RawViews`
- **Decided:** skip the engine's JSON copy of each observation for our decider. Verified identical with and without it.
- **Why:** that copy (about 3,000 recent events per decision) made native runs only a few times faster than the official runner.
- **Rejected:** keeping the copy, which is about 65× slower.
- **Caveat:** the agent must not modify its view. Re-run the `-detach` check whenever the agent changes substantially (v6).

## 2026-12-05: Genes are consts in the agent, vars in the lab copy
- **Decided:** the generator turns the agent's top-level consts into vars. One process runs one genotype, so genotypes never share state.
- **Why:** submitted agents may not have package vars, and the official runner rejects `agentParameters`.

## 2026-12-05: Experiments run in WSL
- **Decided:** run Go in WSL Ubuntu (Go 1.27.0 in `~/.local/go`) on the same checkout, through `/mnt/c`.
- **Why:** Smart App Control is enforced on the main Windows machine and blocks freshly built executables, including the
  official runner's `strategy.exe`.
- **Rejected:** turning SAC off (Windows can only turn it back on with a reset) and Docker (heavier, same result).

## 2026-12-05: Analysis in Python with pinned, older wheels
- **Decided:** numpy 1.26.4, pandas 2.2.2, matplotlib 3.8.4 and scipy 1.13.1 (`requirements.txt`).
- **Why:** SAC blocked a DLL in the newest numpy wheel; these established releases load.

## 2026-12-05: v6 learns how harsh its world is
- **Decided:** PLASTIC estimates the blight rate from the crop events it observes, kept in memory across meteors. ORACLE
  reads `Settings.blightChance` and is the upper-bound control.
- **Why:** plasticity means responding to experienced cues. Reading the setting would make H3 trivial.

## 2026-12-05: Knockouts are one `knockout` const in the agent
- **Decided:** `knockout` is "" in the submission. A strain sets it to `pacemaker` (no pledges, proposals, votes or Justice
  orders), `stalk` (no donations or Trade relief), `psf` (no quota motions, abstains on quota votes), `sporulation` (no insured
  appetite), or `solo` (all of these except eating). Harvest is never knocked out.
- **Why:** gene values alone cannot express a clean knockout. With generosity 0, Trade still sends relief, and no restraint
  value stops quota motions. A single switch keeps the submitted behaviour identical, which was verified on 3 baselines.
- **Rejected:** separate bool genes (more surface in the submitted agent) and lab-only patches to the generated copy (the
  experiment would no longer test the code we submit).

## 2026-12-05: The headline row gets 20 held-out seeds
- **Decided:** growth 40 (the row F1 and F3 are drawn from) uses seeds 101–120. Every other cell uses 101–110. Seeds
  111–120 live in `results/grid-v1-s111/`.
- **Why:** the plan specified 20 seeds for the headline cells, and the first sweep ran 10 everywhere.

## 2026-12-05: H1/H2 are "n/a" where organising never pays
- **Decided:** if WT − SOLO is ≤ 0 at every blight level (growth 25), the report marks H1 and H2 "n/a (never pays)"
  instead of applying the rule literally.
- **Why:** the literal rule passes there on a *shrinking disadvantage* (ρ = 0.97 as everyone dies), which is not the advantage
  H1 is about. The primary test (growth 40) is unaffected, and the rule is not changed after seeing the results.

## 2026-12-05: Results are committed on the lab branch
- **Decided:** commit `results/grid-v1*/` (about 7 MB of CSVs), `results/analysis/` and `results/figs/`.
- **Why:** teammates can re-run or extend the analysis without 45 minutes of simulation, and the report's numbers stay
  traceable to the worlds behind them. The branch is never PR'd upstream, so it does not affect the submission. Upstream's
  `.gitignore` excludes `experiments/**/results/`, so these are added with `git add -f`, on this branch only.
- **Rejected:** regenerating on demand. That needs WSL/Go and the exact sweep commands, which makes the evidence harder to audit.

## 2026-12-05: `-trace` for single-world diagnosis
- **Decided:** the harness can log every plot's state each day. It found the growth-25 mechanism: zero surplus plus the
  Trade rep's relief stockpile leads to compounding field collapse. It only reads state: the same world with and without
  `-trace` gives identical CSVs.

## 2026-12-05: v6 splits relief between concurrent blights (a shared relief plan)
- **Decided:** every Dicty Trade rep computes the same assignment of reps to blighted plots from the public view: the blighted
  plots, their needs, and each rep's last public balance. The plan maximises the number of residents saved (ties: most slack on the thinnest
  rescue, then most useful carrots). It is an exhaustive search (6 plots give at most 15,625 assignments), switching to a greedy fallback above 50,000.
- **Why:** a trace of v5 at 8% blight (growth 40, training seeds 1–3, `-trace` now logs crop events) found **all 24 lost plots on days
  with 2–3 concurrent blights**, often with plenty in store: 232 carrots in the unblighted reps against 120 needed. v5 sends
  every rep's relief to the neediest plot. A second blighted plot is then saved only by the first one's own rep, and a third gets nothing.
  At 20% blight, 104 of 126 losses fell on days with more than one blight.
- **Rejected:** a bigger fund (the fund was not short) and messaging (the game has none). A deterministic plan computed from shared
  information needs no communication, much as Dicty cells all respond to the same cAMP field.
- **Caveat:** other teams' reps do not follow the plan (built-ins send to the lowest-ID blighted plot). This is measured with the SPLIT− strain.

## 2026-12-05: v6 learns the blight rate at each day's close
- **Decided:** count crop events on every plot in the `close` phase. By then each blight has resolved to rescued or failed, and excluded
  cells still get a close decision, so no cell stops watching. A trial is an occupied plot-day from day 4 on (the engine draws no crop
  events on days 1–3). A plot lost this month is remembered so it is not counted again. The belief is the mean of a Beta posterior with
  prior Beta(2, 48): mean 4%, worth 50 plot-days, about a third of a month. It is kept in private memory across meteors.
- **Why:** the engine draws one Bernoulli per occupied plot per day, so the posterior mean is the natural estimator. At 162 plot-days
  a month, its SD after 12 months is about 0.4 pp at 4% blight.
- **Rejected:** updating only at month boundaries (the plan's "month 1 behaves like v5"). It delays the response in a harsh world by a
  month and gains nothing, because with no data the belief is the prior and v6's fund target at 4% equals v5's.

## 2026-12-05: v6 sizes the relief fund by concurrent-blight risk
- **Decided:** each rep's share of the fund is (residents of the k largest other plots) / (reps − k). Here k is the smallest number of
  simultaneous blights that is exceeded on at most 1% of days, under Binomial(other plots with a rep, believed rate). It is zero
  when k = 0 (a belief below about 0.2%): no fund is needed, and every cell may eat its surplus.
- **Why:** at 4% this rule gives k = 2 and (60 + 60) / 4 = 30 carrots, exactly v5's "half the largest other plot", so the default
  world is unchanged. It grows with blight (k = 3 at 20%: 57 carrots, nearly a full store) and vanishes when blight never comes.

## 2026-12-05: the fund is built only from a surplus
- **Decided:** the Trade rep stockpiles (harvests two days' need) only where a full field's sustainable yield K·r/(1+r)
  exceeds its residents' need, and only while the fund target is positive. Otherwise it harvests like a resident. The quota trigger
  moves from a fixed 70% to the MSY stock K/(1+r).
- **Why:** the growth-25 trace (F1b): with zero surplus, the stockpile is taken from the field's capital and compounds into collapse.

## 2026-12-05: v6 evaluation design and the H3 rule (fixed before any held-out run)
- **Genotypes:** PLASTIC (the submission), ORACLE (reads `blightChance`, an upper bound), FIXED (believes 4% for ever, which isolates learning)
  and SPLIT− (v6 with v5's relief targeting, which isolates the plan). WT and SOLO are taken from grid-v1: the engine and seeds are unchanged.
- **Reaction-norm fit:** training seeds 1–10, growth 40, clonal and mixed, ORACLE belief (so each row is fitted at its true rate).
  Candidates are stalk ∈ {0.3, 0.6, 1.0} × sporulation ∈ {0, 0.5, 1.0}. Per blight level, take the combination with the highest survival
  averaged over the two populations; among those within 0.5 pp of the best, take the highest mean satisfaction.
- **H3 rule:** per cell, compare PLASTIC − WT, paired by held-out seed. If the survival CI (95% bootstrap) excludes 0, that cell is a win or
  loss on survival. Otherwise satisfaction decides it in the same way, and if neither CI excludes 0 it is a tie. H3 is supported if PLASTIC
  has no loss in the default cell (4%, growth 40) and wins a majority (≥ 20) of the 39 off-default cells. Clonal is primary, mixed secondary.
- **Also reported, not tested:** PLASTIC − FIXED (what learning adds), ORACLE − PLASTIC (what learning costs) and v6 − SPLIT− (what the plan adds).

## 2026-12-05: the submission gate's "no worse" (fixed before the v6 gate runs)
- **Decided:** the gate compares PLASTIC with v5 WT in the mixed population (50 Dictys among five other teams) at the default
  world (4%, growth 40) and the team's harsh world (5%, growth 35), held-out seeds 101–120, paired by seed. PLASTIC is "no worse"
  in a world if neither 95% bootstrap CI of PLASTIC − WT, for survival or for satisfaction, lies entirely below 0. v5 is rebuilt from commit 4632f8e in a worktree, so both strains run on the same engine and seeds.
- **Why:** mixed worlds are the ones the official runner plays; the gate protects the submission, not the hypothesis, so a tie passes.

## 2026-12-05: the gate caught a 0.5 pp regression; v6.1 keeps v5's stalk as a floor
- **Found:** v6 as fitted fails the submission gate in the default mixed world: survival −0.5 pp [−1.0, −0.1] against v5 (seeds 101–120;
  satisfaction +0.6 [−0.1, +1.3]). The harsh world passes (−0.1 [−0.6, +0.4]).
- **Cause (training seeds only):** the norm gives stalk 0.3 at 0–4% blight. In mixed worlds stalk 0.3 is below 0.6 at every low blight
  level (−0.10, −0.41, −0.71 pp at 2/4/6%), but clonal survival sits at 100% there, so averaging the two populations halved the loss
  and put it inside the 0.5 pp tie band, where satisfaction picked the stingier stalk. The relief plan is not the cause: in mixed
  training worlds v6 at stalk 0.6 matches v5 (94.98% vs 94.90% at 4%).
- **Decided:** H3 is still tested on v6 exactly as pre-registered (grid-v6). The submission is **v6.1**: the same fit rule with candidates
  restricted to stalk ≥ 0.6 (never give less than v5 did), refitted on training seeds 1–10 only. v6.1 must pass the same gate on
  **fresh seeds 121–140**, never used before; seeds 101–120 are reported too.
- **Rejected:** re-fitting on the gate seeds (that would tune on held-out data), and submitting v6 with a known regression.
- **Result:** v6.1 passes on seeds 121–140 (default −0.2 pp [−0.8, +0.4], harsh −0.3 [−1.3, +0.8]) and on 101–120 (−0.1, +0.0),
  satisfaction within CI everywhere: a tie with v5 in mixed worlds. In code v6.1 is the fitted table plus a gene `stalkFloor = 0.6`;
  the v6 strains' genotype files set it to 0. `results/check-v61/` shows both reproduce their gate runs byte for byte
  (results, events and monthly logs).

## 2026-12-05: H4, aggregation vs dispersal (fixed before any aggregation run)
- **Why:** Dicty's defining behaviour is aggregating, but our cells never gather on the map: `defaultPlot` spreads them over every
  plot in proportion to capacity, the same plot every month. A traced mixed world (seeds 101–102) shows 2–13 Dictys per plot,
  never more than 23% of a plot. No other team's agent aggregates either (G6 spreads by index, G2 picks the best plot, built-ins
  spread by ID), so this is also the gap that makes Dicty distinct.
- **Mechanism (gene `aggregate`):** at the monthly placement every Dicty ranks plots the same way from fixed public data
  (capacity, largest first; then plot ID), with no need to recognise each other. `"spread"` is v6.1. `"fill"` joins the
  first plot in that ranking whose residents so far are below its capacity in agents (capacity / capacityPerAgent), so
  Dictys stream into a few bodies but never knowingly overcrowd one. `"centre"` sends every Dicty to the top plot.
  Placement is sequential in a shuffled order and each agent sees who has settled, so `"fill"` works without messages.
- **Our expectation, stated now:** dispersal may win. A Trade rep cannot relieve its own plot, so a plot is rescued only by
  other plots' reps; gathering removes friends from the plots that would rescue us and makes each blight bigger.
- **Pilot (chooses the variant):** training seeds 1–10, growth 40, blight 4/8/14%, clonal and mixed. The variant with the
  higher mean survival of our cells in mixed worlds goes forward.
- **H4 test:** that variant against v6.1 on held-out seeds 101–120, growth 40, every blight level, both populations, with the
  H3 per-cell rule (a win or loss only when the paired 95% CI excludes zero). H4 is supported if the mixed default cell is a
  win and no more than 1 of the 8 mixed cells is a loss.
- **Ship only if:** H4 is supported and the aggregating strain passes the submission gate against v5 on fresh seeds 141–160.
  Otherwise v6.1 stays the submission and H4 is reported as tested.
- **Result (2026-12-05):** the pilot picked `fill` (mixed mean survival 26.1% against `centre` 0.1% and v6.1 70.4%). On
  held-out seeds 101–120 it ties v6.1 in all 8 clonal cells and loses all 8 mixed cells (default −43.4 pp [−48.5, −38.9]).
  **H4 not supported.** Crowded fields starve cells (196 of ours excluded for starvation per default mixed world, against 0)
  and bigger plots fail more often. v6.1 stays the submission; `aggregate` stays as a lab gene, default `"spread"`, which
  reproduces v6.1 byte for byte. No gate run was needed.

## 2026-12-07: Dicty v8 takes Soong's Dialists v7 (fixed before any v8 run)
- **Found:** Soong's Dialists v7 (commit 2d97d4d, merged upstream as PR #20 on 7 Dec) beats v6.1 in mixed worlds on gate seeds
  101–140: our survival +8.3 pp [+4.9, +12.3] default and +10.5 [+6.4, +14.9] harsh, satisfaction +16. Leave-one-out inside v7
  (a copy of v7 with each change behind a switch, run on the 4632f8e harness; all switches off reproduces `gate-v5` byte for byte):
  electing ourselves to Trade carries +7.8 / +9.5 pp survival; always taking our regrowth share +1.7 / +0.9 satisfaction; the 85%
  quota trigger +1.5 / +1.1 satisfaction; appetite 0.8, voteYes 0.3, exact aid and voting against loose quotas change nothing.
  Mechanism: v5 and v6.1 nominate `Residents[0]`, so in mixed worlds only about a sixth of Trade reps, who hold our donations, are
  ours (17% of relief gifts are ours). With self-nomination that is 41%, rescues go 88% → 96% and failed plots 8.6 → 3.0 per
  default world. Results in `results/bench-v7/`.
- **Decided:** v8 = v6.1 + `kin` (whoever proposes a Trade election nominates itself) + `looseNo` (vote against looser quotas
  too, as the README already claimed). Two more of v7's changes are genes chosen on training seeds: `forage` (take our regrowth
  share every day) and `psfLevel` (quota trigger at the MSY stock, 0, or at 85%). Not taken: appetite 0.8 (v6.1's sporulation
  already eats more below 10% blight), voteYes 0.3 (no effect), exact aid (v6.1 already sends exactly the shortfall).
- **Choice rule (training seeds 1–20, mixed):** worlds (4%, 30), (4%, 40), (8%, 30), (8%, 40) and (5%, 35). Keep `forage`, and
  keep the 85% trigger, if against v8 without it the paired 95% CI of our survival lies entirely below 0 in none of the five worlds
  and the mean satisfaction effect over the five is positive.
- **Gate:** the bar is now v7, the upstream submission. v8 against v7 on fresh seeds 141–160, default and harsh mixed worlds;
  pass if neither CI (survival, satisfaction) lies entirely below 0. Seeds 101–140 are reported too. Pass: PR v8 upstream in
  place of v7. Fail: v7 stays; v8 is reported as a lab strain.
- **Old genotype files** now set `kin: false, forage: false, psfLevel: 0, looseNo: false`, so each still names the strain it was
  run as. Checked by rerunning `v61` on gate seeds 101–120 against `results/gate-v61`.
- **Why `kin`:** Dicty's fruiting body can be exploited by non-kin cells that join it; kin discrimination (the *tgr* genes) is
  its defence. Ours is cruder: the cell that calls the election stands for it, so the store is held by one of us.
- **Result (2026-12-07):** the choice rule keeps both: the 85% trigger (satisfaction +0.6 to +1.4 in all five worlds, no survival CI
  below 0) and `forage` (+0.1 to +3.1). **v8 passes the gate** against v7 on seeds 141–160: survival +0.8 pp [−0.0, +1.7] default and
  +1.5 [−0.0, +3.1] harsh; satisfaction +1.8 [+0.3, +3.5] and +2.6 [+0.5, +5.0]. On seeds 101–140 also no CI below 0. Inside v8, `kin`
  is worth +8.3 pp [+4.9, +12.5] (default) and +11.2 [+7.2, +15.8] (harsh). Mixed niche at 90% (grid seeds 101–110, growth-40 row
  101–120): 11 cells for v5 and v6 → 16 for v8; edge at growth 40 from 4% to 8% blight. `check:agents` passes; official runner =
  dictylab byte for byte (v8, seeds 42–43, 2 months, 8% blight). v8 is the submission. Analysis: `analysis/v8.py` → `results/analysis/v8.md`, F2c.
- **Found after the gate (not acted on):** in all-Dicty worlds v8 loses to v6.1 as blight rises (−0.7 pp at 4%, −5.5 at 14%, −16.6
  at 20%, growth 40), so the clonal niche is 23 cells against v6's 27 and the clonal edge 14% against 20%. A knockout run (clonal,
  seeds 101–110) puts it on `forage`: −13.1 pp [−15.7, −10.3] at 20%, starvation 47 → 497 exclusions per world. When every cell takes
  its regrowth share and gives the surplus to Trade (stalk 1 at high blight), the field drains into a fund nobody eats. Among strangers
  the same regrowth goes to other teams anyway, so `forage` costs nothing there: it is a competitive trait.
- **Rejected:** changing `forage` now (e.g. forage only while the reaction norm still eats surplus). The gate passed under fixed rules,
  the submission plays mixed worlds, and a fix chosen after seeing held-out grid results would need its own training choice and fresh
  seeds. Reported as a trade-off and as the obvious next experiment.
