# Principal PCC Staffing Optimization Engine

**Rize Prescriptive AI Final Project (Phase 1 + 2)** · Ivan Gopei

A decision support system for staffing **Principal Financial Group's Participant Contact Center (PCC)**, the call center that 401(k) participants call about their retirement accounts. Phase 1 finds every efficient tradeoff between **weekly staffing cost** and **service level** (the share of calls answered within 30 seconds). Phase 2 adds a decision agent that filters those plans with real business constraints, picks one based on the situation and explains why.

**Current recommendation (Dec 2026): run plan P119**, about 46 specialists on the phones on average, 35% licensed, ~$111K/week, 84.5% answered within 30s, 2.5% hang ups. Full write up in [`FINAL_RECOMMENDATION.txt`](FINAL_RECOMMENDATION.txt).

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

**Constraints modeled:** open 7am–9pm CT with at least 4 agents per block · evening pay differential · investment calls routed only to licensed agents · fixed trained headcount of 100 (new hires need about 3 months of training), with overtime above 4,000 paid hours · 80/30 service target (enforced in Phase 2).

## Phase 1: optimization engine

### How it works

1. **Demand** (`data/generate_data.py`): one synthetic week of calls (Mon–Fri, 280 fifteen-minute blocks, ~21,000 calls). The intraday and weekly shape follows the public Anonymous Bank call-center data: a late-morning peak, a smaller early-afternoon peak, quiet evenings, and a Monday-heavy week. Poisson noise is added on top.
2. **Candidate plans**: 120 plans sampled across the two decision variables (fixed seed 42).
3. **Scoring**: each plan is evaluated block by block with queueing models. **Erlang C** gives service level and **Erlang A** gives the abandonment (hang-up) rate, with separate queues for licensed and general calls. Cost includes shrinkage (30%) and overtime.
4. **Pareto analysis** (`optimization_engine.ipynb`): flags dominated vs. efficient plans, shows how much dominated plans could save by switching, picks five strategic points, and visualizes the tradeoff space.

![Three-panel analysis](images/pareto_analysis.png)

### Key findings

- **26 of 120 plans (22%) are Pareto optimal.** The other 94 can be beaten on both cost and service at once. The median dominated plan leaves about **$7.7K/week (~$400K/year)** on the table.
- **Skill mix is the main source of waste.** Dominated plans mostly have a licensed/unlicensed split that does not match the call mix. Fixing the mix improves service at no extra cost.
- **The 80/30 target costs about $103K/week** at its cheapest (plan P086). Note the equity pick P067 is cheaper but lands at 79.49%, just under the target, so P086 is the cheapest plan that actually meets it. That is ~$1.3M/year more than the leanest efficient plan (61% service) and ~$1.4M/year less than the max-service plan (94.5%).
- **Overtime is the cliff.** Past 4,000 paid hours, every hour costs 1.5×, and headcount cannot be added in the short term.

| Strategy | Plan | Staffing factor | Licensed | Weekly cost | Service level | Abandon |
|---|---|---|---|---|---|---|
| Balanced (max total score) | P006 | 1.38 | 35% | $116,819 | 91.4% | 1.6% |
| Equity (min gap) | P067 | 1.25 | 35% | $101,138 | 79.5% (just under target) | 3.2% |
| Cost priority | P019 | 1.00 | 20% | $77,689 | 61.2% | 12.9% |
| Service priority | P106 | 1.50 | 40% | $130,662 | 94.5% | 1.0% |
| Custom (30% cost / 70% service) | P068 | 1.45 | 35% | $124,250 | 94.1% | 1.1% |

## Phase 2: decision agent

![Agent architecture](images/agent_architecture.png)

The agent works in 3 stages:
1. **Pareto frontier**: 120 plans -> 26 efficient ones (Phase 1)
2. **Constraint filter**: 5 business limits cut that to 6
3. **Heuristic pick**: reads the scenario, picks a decision rule, scores the remaining plans on 6 factors (cost, service, hang ups, overtime room, consistency across the day, licensed mix) and writes an executive summary

### Business constraints
| constraint | limit | type | why |
|---|---|---|---|
| Service level floor | 80% answered in 30s | soft | standard call center target, plan sponsors judge Principal on it |
| Hang up cap | 3% | soft | industry avg ~5.9%, financial services ~6.9%, top quartile under 3% (Talkdesk, SQM) |
| Licensed coverage | at least 30% licensed | hard | investment questions need FINRA registered reps, ~33% of the workload |
| Overtime cap | 800 h/week | hard | burnout drives call center turnover, new hires take ~3 months to train |
| Weekly budget | $120K | soft | Q3 2026 retirement margins fell and EPS missed estimates |

Hard limits are never broken. If no plan passes, the agent keeps the hard limits, picks the closest plan and flags what needs leadership approval.

![Constraint filtering](images/constraint_filtering.png)

### Decision rules
| rule | used when | leans on |
|---|---|---|
| Cost priority | budget cut | cost |
| Service priority | service targets raised | service, hang ups, consistency |
| Balanced | normal week | even mix |
| Resilience | demand spike or short staffed | overtime room, consistency |
| Equity | asked for | best worst-case between cost and service |

Scoring is distance to a "perfect" plan (compromise programming), weighted by the rule.

### Scenario results
| scenario | rule | pick | weekly cost | answered < 30s | needs approval |
|---|---|---|---|---|---|
| Normal operations | Balanced | P080 | $110,057 | 86.9% | no |
| Budget cut (-10%) | Cost priority | P120 | $104,443 | 83.4% | no |
| Market volatility surge (+20% calls) | Resilience | P120 | $133,570 | 85.2% | no |
| Staffing shortage (88 people) | Resilience | P067 | $106,294 | 79.5% | yes |
| Sponsor SLA tightening (85/30) | Service priority | P006 | $116,819 | 91.4% | no |

![Scenario comparison](images/scenario_comparison.png)

### Phase 2 findings
- Constraints shrink 26 efficient plans down to 6, all in the middle of the frontier. The cheap end fails service and hang ups, the expensive end fails overtime and budget.
- Licensing removes plans that look fine on a cost vs service chart but dont have enough licensed people for investment calls.
- With 88 specialists nothing works. The agent keeps the overtime limit and asks leadership to accept 79.5% service for now. Real fix is hiring or cross training.
- What-if: under about $104K a week no plan meets everything. Over ~$117K more budget doesnt change the pick.
- Current outlook (Q3 2026 cost pressure + ~4% more participants, $115K budget): **P119**.

![Executive summary](images/executive_summary.png)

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
├── optimization_engine.ipynb   # phase 1 (sections 1-8) + phase 2 agent (sections 9-18)
├── FINAL_RECOMMENDATION.txt    # agent output for the current scenario
├── data/
│   ├── generate_data.py        # builds both csvs, queueing model + all assumptions
│   ├── README.md               # sources, data dictionary, assumptions
│   ├── interval_demand.csv     # 280 fifteen-minute blocks of synthetic call demand
│   └── staffing_plans.csv      # 120 scored staffing plans
├── images/
│   ├── exploration.png         # phase 1 exploratory charts
│   ├── pareto_analysis.png     # phase 1 three-panel chart
│   ├── pareto_frontier.png     # phase 1 frontier
│   ├── constraint_filtering.png
│   ├── scenario_comparison.png
│   ├── what_if_analysis.png
│   ├── agent_architecture.png
│   └── executive_summary.png
└── requirements.txt
```

## Data sources

More detail in [`data/README.md`](data/README.md).

- **Public dataset (pattern reference):** Guedj, I. & Mandelbaum, A. (2000). *Anonymous Bank Call-Center Data*. Technion SEE Center. https://see-center.iem.technion.ac.il/databases/AnonymousBank/, analyzed in Brown et al. (2005), *JASA* 100(469). The arrival shape is modeled on this data; the raw call logs are not included in this repo.
- **Principal-specific parameters** (from the project proposal research): hours of operation, ~50 calls/specialist/day, ~3 months of training, and licensed vs. unlicensed specialists (Principal Careers blog, 2024). Business context: Principal FY2025 10-K and 2026 outlook.
- **Pay:** BLS median for customer service representatives, $21.53/hr (May 2025).
- **Phase 2 constraints and scenario:** Principal Q3 2026 earnings release (Oct 26, 2026), Talkdesk 2021 KPI benchmark report, SQM/ICMI benchmarks, FINRA registration rules.
- **Assumed** (listed in `data/generate_data.py`): 25% investment calls, 6- and 9-minute handle times, 3-minute average caller patience, 30% shrinkage, 10% evening differential, $3/hr licensed premium, 80/30 target.

## Limitations

- The demand is synthetic: it is shaped after a public bank call center, not Principal's real call logs. One week does not capture market-drop or open-enrollment spikes.
- Erlang C ignores hang-ups, so service level is slightly conservative. Blocks are treated independently, and idle licensed agents do not take general calls.
- Staffing is modeled as agents per block, not real shift schedules (four 10-hour days, shift bids).
- Costs are labor only and use a public median wage, not Principal's actual pay.
- The agent's weights and thresholds are my assumptions from public benchmarks, not Principal's actual SLAs or budget. They're all in one dict so they're easy to change.
- Scenarios assume staffing is planned for the new demand. A same-day surprise spike would hurt service more.
- Rule choice is simple if/else on the scenario.
