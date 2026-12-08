# Data

Both files are made by `generate_data.py` in this folder (seed 42, so running it again gives the exact same files).

## Where it comes from

- **Call pattern**: shaped after the public Anonymous Bank call center data (Guedj & Mandelbaum, 2000, Technion SEE Center, https://see-center.iem.technion.ac.il/databases/AnonymousBank/), analyzed in Brown et al. (2005), JASA 100(469). Late morning peak, smaller early afternoon peak, quiet evenings, busy Mondays. The raw logs are not in this repo, I only used the pattern.
- **Principal details**: 7am-9pm CT hours, about 50 calls per specialist per day, licensed vs unlicensed specialists, ~3 months of training. From Principal's careers blog (2024) and my proposal research.
- **Pay**: BLS median for customer service reps, $21.53/hr (May 2025).
- **Everything else is an assumption** and listed at the top of `generate_data.py`.

Demand is synthetic. It is not Principal's real call data.

## interval_demand.csv (280 rows)
One week (Mon-Fri), one row per 15 minute block.

| column | meaning |
|---|---|
| day | Mon-Fri |
| block_start | start time of the block (CT) |
| hour | start time as a decimal hour, 9.5 = 9:30 |
| is_evening | True for 5pm-9pm blocks (10% pay differential) |
| calls_total | calls arriving in the block |
| calls_general | calls any specialist can take |
| calls_investment | calls that need a licensed specialist |

## staffing_plans.csv (120 rows)
Each row is one candidate staffing plan scored against the demand week.

| column | meaning |
|---|---|
| plan_id | P001-P120 |
| staffing_factor | agents on the phones per block / offered workload (decision variable, 1.0-1.5) |
| licensed_share | share of on-phone agents who are licensed (decision variable, 0.2-0.5) |
| weekly_cost | labor cost for the week: wages, evening diff, licensed premium, overtime (objective 1, minimize) |
| service_level | share of calls answered within 30s, Erlang C (objective 2, maximize) |
| abandon_rate | share of callers who hang up before an agent picks up, Erlang A |
| paid_hours | phone hours / (1 - 30% shrinkage) |
| overtime_hours | paid hours over 100 specialists x 40h |
| avg_agents_on_phones | average agents on the phones per block |
| blocks_below_80pct | number of the 280 blocks where under 80% of calls got answered in 30s |

## Main assumptions
| assumption | value |
|---|---|
| calls per day (base) | 4,200, Mon 1.20x down to Fri 0.90x |
| investment call share | 25% |
| handle time | 6 min general, 9 min investment |
| caller patience | 3 min average |
| shrinkage | 30% |
| evening differential | +10% (5-9pm) |
| licensed premium | +$3/hr |
| overtime | 1.5x past 4,000 paid hours |
| service target | 80% in 30 seconds |
