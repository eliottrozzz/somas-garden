# Submission gate: PLASTIC (gate-v6) vs WT (gate-v5), mixed population, seeds 101-120

Rule (DECISIONS.md): pass if neither 95% CI of PLASTIC − WT (survival, satisfaction) lies entirely below 0.

| World | seeds | WT survival | PLASTIC survival | Δ survival [95% CI] | WT satisfaction | PLASTIC satisfaction | Δ satisfaction [95% CI] | world survival WT → PLASTIC | gate |
|---|---|---|---|---|---|---|---|---|---|
| default (4%, growth 40) | 20 | 91.7% | 91.1% | -0.5pp [-1.0, -0.1] | 235.6 | 236.2 | +0.6 [-0.1, +1.3] | 91.7% → 91.2% | **FAIL** |
| harsh (5%, growth 35) | 20 | 86.4% | 86.3% | -0.1pp [-0.6, +0.4] | 224.9 | 225.6 | +0.7 [-0.3, +1.5] | 86.4% → 86.3% | **pass** |

Gate: **FAILED**.
