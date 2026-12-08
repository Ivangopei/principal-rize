# Principal PCC Staffing Optimization Engine

**Rize Prescriptive AI Final Project, Phase 1** · Ivan Gopei

A multi-objective optimization engine for staffing **Principal Financial Group's Participant Contact Center (PCC)**, the call center that 401(k) participants call about their retirement accounts. It finds every efficient tradeoff between **weekly staffing cost** and **service level** (the share of calls answered within 30 seconds).

![Pareto frontier](images/pareto_frontier.png)

## The problem

| | Objective | Direction |
|---|---|---|
| Objective 1 | Weekly staffing cost: wages, 10% evening differential, $3/hr licensed premium, 1.5× overtime | Minimize |
| Objective 2 | Service level: % of calls answered within 30 seconds | Maximize |

More agents cost more. Too few agents and callers wait or hang up, and queues get much worse as agents approach 100% utilization. There is no single right answer, only a **Pareto frontier** of efficient plans.

**Decision variables**
- `staffing_factor`: agents on the phones per 15-minute block as a multiple of the offered workload (1.0 to 1.5)
- `licensed_share`: share of on-phone agents who are licensed (0.20 to 0.50). Investment calls (25% of volume) can only go to licensed agents.

**Constraints modeled:** open 7am–9pm CT with at least 4 agents per block · evening pay differential · investment calls routed only to licensed agents · fixed trained headcount of 100 (new hires need about 3 months of training), with overtime above 4,000 paid hours · 80/30 service target (tracked; enforced in Phase 2).

## How it works

1. **Demand** (`data/generate_data.py`): one synthetic week of calls (Mon–Fri, 280 fifteen-minute blocks, ~21,000 calls). The intraday and weekly shape follows the public Anonymous Bank call-center data: a late-morning peak, a smaller early-afternoon peak, quiet evenings, and a Monday-heavy week. Poisson noise is added on top.
2. **Candidate plans**: 120 plans sampled across the two decision variables (fixed seed 42).
3. **Scoring**: each plan is evaluated block by block with queueing models. **Erlang C** gives service level and **Erlang A** gives the abandonment (hang-up) rate, with separate queues for licensed and general calls. Cost includes shrinkage (30%) and overtime.
4. **Pareto analysis** (`optimization_engine.ipynb`): flags dominated vs. efficient plans, shows how much dominated plans could save by switching, picks five strategic points, and visualizes the tradeoff space.

![Three-panel analysis](images/pareto_analysis.png)

## Key findings

- **26 of 120 plans (22%) are Pareto optimal.** The other 94 can be beaten on both cost and service at once. The median dominated plan leaves about **$7.7K/week (~$400K/year)** on the table.
- **Skill mix is the main source of waste.** Dominated plans mostly have a licensed/unlicensed split that does not match the call mix. Fixing the mix improves service at no extra cost.
- **The 80/30 target costs about $103K/week** at its cheapest (plan P086). That is ~$1.3M/year more than the leanest efficient plan (61% service) and ~$1.4M/year less than the max-service plan (94.5%).
- **Overtime is the cliff.** Past 4,000 paid hours, every hour costs 1.5×, and headcount cannot be added in the short term.

| Strategy | Plan | Staffing factor | Licensed | Weekly cost | Service level | Abandon |
|---|---|---|---|---|---|---|
| Balanced (max total score) | P006 | 1.38 | 35% | $116,819 | 91.4% | 1.6% |
| Equity (min gap) | P067 | 1.25 | 35% | $101,138 | 79.5% | 3.2% |
| Cost priority | P019 | 1.00 | 20% | $77,689 | 61.2% | 12.9% |
| Service priority | P106 | 1.50 | 40% | $130,662 | 94.5% | 1.0% |
| Custom (30% cost / 70% service) | P068 | 1.45 | 35% | $124,250 | 94.1% | 1.1% |

## Running it

```bash
git clone https://github.com/Ivangopei/principal-rize
cd principal-rize
pip install -r requirements.txt
python data/generate_data.py            # optional, rebuilds the csvs (same seed = same output)
jupyter notebook optimization_engine.ipynb   # then Kernel > Restart & Run All
```

## Repository structure

```
├── optimization_engine.ipynb   # main analysis: validation, Pareto frontier, strategies, charts
├── data/
│   ├── generate_data.py        # builds both csvs, queueing model + all assumptions
│   ├── interval_demand.csv     # 280 fifteen-minute blocks of synthetic call demand
│   └── staffing_plans.csv      # 120 scored staffing plans (the optimization dataset)
├── images/
│   ├── pareto_analysis.png     # three-panel visualization
│   ├── pareto_frontier.png     # executive frontier chart
│   └── exploration.png         # exploratory charts
└── requirements.txt
```

## Data sources

- **Public dataset (pattern reference):** Guedj, I. & Mandelbaum, A. (2000). *Anonymous Bank Call-Center Data*. Technion SEE Center. https://see-center.iem.technion.ac.il/databases/AnonymousBank/, analyzed in Brown et al. (2005), *JASA* 100(469). The arrival shape is modeled on this data; the raw call logs are not included in this repo.
- **Principal-specific parameters** (from the project proposal research): hours of operation, ~50 calls/specialist/day, ~3 months of training, and licensed vs. unlicensed specialists (Principal Careers blog, 2024). Business context: Principal FY2025 10-K and 2026 outlook.
- **Pay:** BLS median for customer service representatives, $21.53/hr (May 2025).
- **Assumed** (listed in `data/generate_data.py`): 25% investment calls, 6- and 9-minute handle times, 3-minute average caller patience, 30% shrinkage, 10% evening differential, $3/hr licensed premium, 80/30 target.

## Limitations

- The demand is synthetic: it is shaped after a public bank call center, not Principal's real call logs. One week does not capture market-drop or open-enrollment spikes.
- Erlang C ignores hang-ups, so service level is slightly conservative. Blocks are treated independently, and idle licensed agents do not take general calls.
- Staffing is modeled as agents per block, not real shift schedules (four 10-hour days, shift bids).
- Costs are labor only and use a public median wage, not Principal's actual pay.

## Next: Phase 2

A decision agent that sits on top of this frontier: it will apply business constraints (80/30 floor, overtime caps, budget), recommend a plan, and explain the tradeoff in executive language.
