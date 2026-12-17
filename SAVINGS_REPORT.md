# Savings model results (synthetic FY25-26 baseline)

Baseline: Rs 96.9 crore, Rs 19.01 per case, 30,000 trips. Constant FY25-26 prices.
Levers are applied one after another, so overlaps are already removed.
Re-run with `python3 savings_model.py`. Assumptions are in `assumptions.csv`.

## Lever waterfall (base case)
| # | Lever | Saving (Rs cr) | % of baseline | Cumulative |
|---|---|---|---|---|
| 1 | Network: nearest capable plant sourcing | 11.0 | 11.3% | 11.3% |
| 2 | Load building and order calendar | 2.9 | 3.0% | 14.3% |
| 3 | Mode shift to rail/coastal (long haul) | 0.9 | 0.9% | 15.2% |
| 4 | Carrier mix: spot to contract, e-auction | 3.5 | 3.6% | 18.8% |
| 5 | Backhaul and triangulation | 0.8 | 0.8% | 19.7% |
| 6 | Turnaround and detention | 2.9 | 3.0% | 22.7% |
| 7 | Fuel, toll, driving behaviour | 1.8 | 1.9% | 24.6% |
| 8 | Freight audit and e-POD leakage | 0.7 | 0.8% | 25.3% |
| | **Total** | **24.5** | **25.3%** | |

Cost per case falls from Rs 19.01 to Rs 14.21.

## Does it reach 30%?
| Case | Real saving (same-price baseline) | Cost per case at FY26 prices | Nominal change vs FY26 after 2 years at 6% inflation |
|---|---|---|---|
| Low (60% of base lever savings) | 15.2% | Rs 16.13 | -4.7% |
| Base | 25.3% | Rs 14.21 | -16.0% |
| High (120%) | 30.3% | Rs 13.24 | -21.7% |

- Only the high case reaches 30%. The base case is about 5 points short.
- Inflation does not close the gap. A saving measured against an equally inflated baseline stays at 25.3%. If the 30% is read as a nominal cut against today's cost, inflation makes it harder: the base case would show only -16% after 2 years.
- Agree with Finance which definition applies. The real-saving definition is the fair one.

*Correction: an earlier version of this report claimed the base case reached 33.5% against an inflation-adjusted baseline. That compared a constant-price end state with an inflated baseline and was wrong.*

## Biggest uncertainty: lever 1 (network sourcing)
Lever 1 is the largest line and the least reliable. It moves trips to the nearest plant that makes the category. It does not model plant capacity, manufacturing cost differences or production planning. The synthetic data also has about 28% cross-plant supply built in, so the headroom here is partly an artefact.

I first ran it at 70% realisation, which gave 36.5% total savings. I judged that too optimistic and set the base to 35%. Sensitivity:

| Network realisation | Total saving |
|---|---|
| 0% | 17.4% |
| 35% (base) | 25.3% |
| 70% | 36.5% |

Without any network change, the other seven levers deliver about 17%. Treat the network lever as the swing factor and test it first on real data.

## Inventory (target: 30% lower)
Days of cover fall from 25.9 to about 21.3, which is **17.7%, short of 30%**.

| Step | Days |
|---|---|
| Baseline (case-weighted) | 25.9 |
| Lead-time reliability (safety stock -40%) | -3.2 |
| Depot pooling, 29 to 22 nodes | -0.6 |
| Order calendar and load building | +1.0 |
| Rail pipeline stock | +0.1 |
| Pull-based replenishment | -1.8 |
| **End state** | **21.3** |

Transport levers alone cannot deliver 30% lower inventory. Reaching it needs lower cycle stock at distributors and depots (planning, ordering and pricing changes), which this model does not cover. Cutting depots also adds secondary-freight cost that is not in the freight numbers above.

## What is not modelled
- One-off and running costs: TMS, control tower, yard automation, rail terminal handling, team and change management.
- Secondary freight (depot to distributor), inbound and inter-plant freight.
- Service impact of rail (+2-3 days) and of consolidated dispatch on specific customer segments.
- Lever savings are assumptions, not measurements. Replace them with pilot results as they arrive.
