import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding="utf-8").read()
R = [
 ("""	appetite  = 0.8
	insurance = 0.5 // relief fund, as a share of the largest other plot's residents
)""",
 """	appetite  = 0.8
	insurance = 0.5 // relief fund, as a share of the largest other plot's residents
	// BENCH ONLY: Soong's v6/v7 code changes behind switches. All true = v7.
	// All false, with appetite 0.5 and voteYes 0.1, = v5.
	selfNominate  = true // v6: elect ourselves to Trade, not Residents[0]
	harvestAlways = true // v6: take our regrowth share even when Food > need
	exactAid      = true // v7: Trade sends min(need, spare), not max(share, ...)
	earlyQuota    = true // v7: quota trigger at 85% stock, not 70%
	voteNoLoose   = true // v7: vote no on too-loose quotas, not abstain
)"""),
 ("""	} else {
		want = max(want, share)
	}""",
 """	} else if harvestAlways || v.Self.Food <= need {
		want = max(want, share)
	}"""),
 ("""Target: v.Self.ID})""",
 """Target: nominee(v, p.Residents)})"""),
 ("""		low := p.Stock != nil && float64(*p.Stock) <= 0.85*float64(p.Capacity)""",
 """		low := p.Stock != nil && float64(*p.Stock) <= (0.5+0.5*restraint)*float64(p.Capacity)
		if earlyQuota {
			low = p.Stock != nil && float64(*p.Stock) <= 0.85*float64(p.Capacity)
		}"""),
 ("""			} else {
				choice = "no" // too tight or too loose
			}""",
 """			} else if voteNoLoose || in.Rule.Amount < level-1 {
				choice = "no" // too tight or too loose
			}"""),
 ("""	amount := min(need, spare)
	a.Gift = &Offer{To: v.Plots[target].Roles["trade"], Amount: amount}
}""",
 """	amount := min(need, spare)
	if !exactAid {
		amount = min(max(share, min(need, spare)), spare)
	}
	a.Gift = &Offer{To: v.Plots[target].Roles["trade"], Amount: amount}
}

func nominee(v View, residents []int) int {
	if selfNominate {
		return v.Self.ID
	}
	return residents[0]
}"""),
]
for old, new in R:
    n = t.count(old)
    assert n == 1, (n, old[:60])
    t = t.replace(old, new)
open(dst, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
