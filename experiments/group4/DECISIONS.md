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
