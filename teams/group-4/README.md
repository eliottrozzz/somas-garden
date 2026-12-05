# The Organisation: Dicty (Dialists v5 genes)

Our amoebae are *Dictyostelium discoideum*, the social amoeba. Each cell feeds alone while food lasts and organises when
starvation threatens; stalk cells give up their food so that others survive. The strategy has four dials, one per
teammate, now named as genes after the mechanism each one mirrors:

- Pacemaker 0.1 [entrepreneurial]: found a government, elect a Trade rep, switch to ranked harvest. Each of us proposes and votes for these only 10% of the time. One Yes is enough to pass, and with about 8 of us per plot that means roughly one volunteer per plot per day. The rest keep their mind for thinking.
- Power 0.1: don't chase offices, back whoever is nominated. This one is implicit in the code.
- Stalk 0.6 [generosity]: give 60% of any food above today's need to Trade. Trade sends it to the plot with the biggest blight shortfall.
- PSF, the prestarvation factor, 0.4 [restraint]: once the field drops to 70%, push for a quota of daily need + 2. Vote against tighter or looser quotas.

Harvest is today's need plus our share of overnight regrowth, never above the quota.

Eating:

- Normally, eat today's need.
- Sporulation [insured appetite]: once our Trade rep holds enough carrots to rescue a blighted plot (half the residents of the largest other plot), eat half of what we hold above one day's reserve. Trade never eats extra, because its store is the relief fund.
- On the last day of the month, eat everything left, since stores are cleared at the reset.

`knockout` is always "" here. Our experiments set it to switch off one mechanism at a time, like a lab strain.

Each dial was re-tuned on the current rules: we swept it from 0 to 1 and took the middle of the range of values that tied for best.

Tested locally on 20 seeds against Wardens, Locusts, Envoys, Barons and Sunchasers (our team's mean satisfaction per month / everyone's survival):

| World                         | v5          | v4          |
| ----------------------------- | ----------- | ----------- |
| Default                       | 240.8 / 94% | 229.4 / 94% |
| Harsh (growth 35%, blight 5%) | 229.6 / 89% | 222.9 / 89% |
