# The Organisation: Dicty v6.1, the plastic social amoeba

Our amoebae are *Dictyostelium discoideum*, the social amoeba. Each cell feeds alone while food lasts and organises when
starvation threatens; stalk cells give up their food so that others survive. v6 adds what real Dicty does too:
aggregation is **plastic**. A cell learns how harsh its world is and invests in the organisation to match.

The team's dials are genes, named after the mechanism each mirrors (old names in brackets):

- **pacemaker** 0.1 [entrepreneurial]: found a government, elect a Trade rep, switch to ranked harvest. Each of us proposes and votes for these only 10% of the time. One Yes is enough to pass, and with about 8 of us per plot that means roughly one volunteer per plot per day. The rest keep their mind for thinking.
- Power 0.1: don't chase offices, back whoever is nominated. This one is implicit in the code.
- **stalk** [generosity]: give part of any food above today's need to Trade. The share follows the blight rate (below).
- **psf**, the prestarvation factor, 0.4 [restraint]: once the field drops to its maximum-sustainable-yield stock K/(1+r) (71% at 40% growth), push for a quota of daily need + 2. Vote against tighter or looser quotas.
- **sporulation** [insured appetite]: once our Trade rep holds our share of the relief fund, eat part of what we hold above one day's reserve. The share follows the blight rate. Trade never eats extra, because its store is the relief fund. On the last day of the month everyone eats everything left, since stores are cleared at the reset.

## What v6 senses (sense.go)

- **How often blight strikes.** At each day's close every cell counts the crop events on every plot (from day 4, when the
  engine starts drawing them) and keeps a Beta-posterior estimate of the daily blight chance in its private memory, across
  meteors. The prior is the default world's 4%, worth 50 plot-days.
- **How much to invest.** A reaction norm, fitted offline on training seeds, maps the believed blight rate to stalk and
  sporulation: give 60% of the surplus to Trade and eat the insured surplus while blight is at most 8%, and give everything
  and eat nothing extra when it is common (10% or more), because there eating the surplus starves cells when the fund runs dry.
  The fit preferred giving only 30% when blight is rare, but in mixed worlds, where the fund is a public good, that cost
  half a point of survival, so v6.1 never gives less than v5 did (`stalkFloor`).
- **How big the fund must be.** Each Trade rep's target is its share of the relief needed on a bad day: the residents of the
  k largest other plots, where k concurrent blights are exceeded on at most 1% of days. At 4% this is exactly v5's target;
  with no blight there is no fund at all.
- **Whether there is a surplus.** Trade only builds the fund where a full field regrows more than its residents eat
  (K·r/(1+r) > need). Otherwise every carrot saved comes out of the field's capital and the plot starves.

## The relief plan

On a day with several blights, v5 sent every rep's relief to the neediest plot, so one plot got far more than it needed and
the others were lost. In v6 every Dicty Trade rep computes the same plan from the public view (which plots are blighted,
what each needs, every rep's last public balance): the assignment of reps to blighted plots that saves the most residents.
Each rep then sends its own part. No messages are needed, much as every Dicty cell responds to the same cAMP field.

## Why our cells don't gather

Real Dicty aggregate into one body. Ours organise on the plot where they live and stay spread over every plot. We tested
gathering (`aggregate`: every Dicty joins the largest plot not yet full) and it lost every mixed world, by 43 points of
survival in the default one: other teams still settle there, so crowded fields starve, and only other plots can rescue a
blighted one. Dicty aggregate only once food runs out; in this game it keeps growing back.

`knockout` is always "" here; `plasticity`, `norm`, `relief` and `aggregate` select lab controls. Our experiments
(`experiments/group4` on the team fork's `group-4/lab` branch) set them to switch off one mechanism at a time, like a lab strain.

## Tested locally

Held-out seeds 101–120, against Wardens, Locusts, Envoys, Barons and Sunchasers (50 of each, 50 of us). Our team's mean
satisfaction per month / everyone's survival:

| World                         | v6.1          | v5            |
| ----------------------------- | ------------- | ------------- |
| Default                       | 235.9 / 91.6% | 235.6 / 91.7% |
| Harsh (growth 35%, blight 5%) | 225.0 / 86.5% | 224.9 / 86.4% |

In these mixed worlds v6.1 ties v5 (fresh seeds 121–140 agree): our relief plan only coordinates our own Trade reps. Its gains
show where most reps are Dictys and blight is common. In all-Dicty worlds at growth 40, monthly survival at 14% blight is
99.2% against v5's 71.2%, and 95.3% against 43.6% at 20% (held-out seeds 101–120; the lab's `results/grid-v61*`).
