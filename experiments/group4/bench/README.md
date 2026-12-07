# Bench: Soong's Dialists v7, one change at a time

Soong's Dialists v7 (commit 2d97d4d, merged upstream as PR #20) is v5 plus seven changes. To see which ones matter,
`make_switched.py` rewrote v7's `agent.go` so that each change sits behind a switch (`v7-switched-agent.go.txt`). All
switches on is v7. All off, with `appetite` 0.5 and `voteYes` 0.1, is v5, and it reproduces `results/gate-v5` and
`results/gate-s121-v5` byte for byte.

v7 has no `sense.go`, so it runs on the v5-era harness, the same one that produced the v5 gate results:

```sh
git archive 4632f8e --prefix=wt/ | tar -x -C /some/dir      # v5-era harness and engine
cp v7-switched-agent.go.txt /some/dir/wt/teams/group-4/agent.go
cp genotypes/s-*.json /some/dir/wt/experiments/group4/genotypes/
cd /some/dir/wt
BLIGHTS=0.04 GROWTHS=40 experiments/group4/sweep.sh results-bench/s101 mixed 101 20 s-v5 s-v7 s-noself ...
BLIGHTS=0.05 GROWTHS=35 experiments/group4/sweep.sh results-bench/s101 mixed 101 20 s-v5 s-v7 s-noself ...
```

Strains (`genotypes/`): `s-v7` (v7), `s-v5` (v5), and v7 without one change each: `s-noself` (stand for Trade),
`s-noharv` (always take the regrowth share), `s-noapp` (appetite 0.8), `s-novote` (vote Yes 30%), `s-noaid` (exact
aid), `s-noearly` (quota at 85%), `s-noloose` (vote no on loose quotas). Results are in `results/bench-v7/`, read by
`analysis/v8.py`. The engine changes upstream since v5 (event text, a decision timeout, a faster view copy) do not change
the game.
