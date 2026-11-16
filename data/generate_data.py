# makes the dataset for the PCC staffing project
#   interval_demand.csv - 1 week of calls (mon-fri, 7am-9pm CT, 15 min blocks = 280 rows)
#   staffing_plans.csv  - 120 staffing plans scored with erlang C / erlang A
# run: python data/generate_data.py   (seed is fixed so you get the same files every time)

import math
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
DATA_DIR = Path(__file__).parent

# all the assumptions in one place (sources in data/README.md)
ASSUMPTIONS = {
    "open_hour": 7,
    "close_hour": 21,
    "interval_minutes": 15,
    "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
    # ~100 specialists x ~50 calls/day (principal careers blog) after shrinkage
    "base_calls_per_day": 4200,
    # mondays are busiest
    "day_multiplier": {"Mon": 1.20, "Tue": 1.05, "Wed": 1.00, "Thu": 0.95, "Fri": 0.90},
    # calls that need a licensed rep
    "investment_call_share": 0.25,
    # handle time in seconds, anon bank avg is 3-4 min, retirement calls assumed longer
    "aht_general_sec": 360,
    "aht_investment_sec": 540,
    # avg time before a caller hangs up
    "mean_patience_sec": 180,
    # 80/30 target
    "sl_threshold_sec": 30,
    "sl_target": 0.80,
    # BLS median customer service rep wage, may 2025
    "base_wage": 21.53,
    "evening_start_hour": 17,
    "evening_differential": 0.10,
    "licensed_premium": 3.00,
    "overtime_multiplier": 1.5,
    # fixed headcount, new hires take ~3 months to train
    "trained_headcount": 100,
    "hours_per_agent_week": 40,
    # time paid but not on phones (breaks, training, meetings)
    "shrinkage": 0.30,
    "min_agents_per_block": 4,
    # search space for the plans
    "n_plans": 120,
    "staffing_factor_range": (1.00, 1.50),
    "licensed_share_range": (0.20, 0.50),
}


def intraday_shape(hour_mid):
    # peak around 10am, smaller one around 2pm, quiet evenings (like the anon bank data)
    return (
        0.25
        + 1.00 * np.exp(-(((hour_mid - 10.0) / 1.6) ** 2))
        + 0.80 * np.exp(-(((hour_mid - 14.0) / 1.8) ** 2))
    )


def build_demand(rng, a=ASSUMPTIONS):
    blocks_per_day = (a["close_hour"] - a["open_hour"]) * 60 // a["interval_minutes"]
    starts = a["open_hour"] + np.arange(blocks_per_day) * a["interval_minutes"] / 60
    shape = intraday_shape(starts + a["interval_minutes"] / 120)
    shape = shape / shape.sum()

    rows = []
    for day in a["days"]:
        expected = a["base_calls_per_day"] * a["day_multiplier"][day] * shape
        calls = rng.poisson(expected)  # noise
        inv = rng.binomial(calls, a["investment_call_share"])
        for i, start in enumerate(starts):
            h, m = int(start), int(round((start % 1) * 60))
            rows.append({
                "day": day,
                "block_start": f"{h:02d}:{m:02d}",
                "hour": start,
                "is_evening": start >= a["evening_start_hour"],
                "calls_total": int(calls[i]),
                "calls_general": int(calls[i] - inv[i]),
                "calls_investment": int(inv[i]),
            })
    return pd.DataFrame(rows)


def erlang_c_service_level(calls, aht, agents, threshold, interval_sec):
    # % answered within threshold. 0 if the queue cant keep up
    if calls <= 0:
        return 1.0
    load = calls * aht / interval_sec
    if agents <= load:
        return 0.0
    b = 1.0
    for k in range(1, agents + 1):  # erlang B recursion, more stable than factorials
        b = load * b / (k + load * b)
    p_wait = b / (1 - (load / agents) * (1 - b))
    return float(max(0.0, 1 - p_wait * math.exp(-(agents - load) * threshold / aht)))


def erlang_a_abandon_rate(calls, aht, agents, patience, interval_sec, max_queue=300):
    # erlang A (M/M/n+M) - share of callers who hang up. still works when understaffed
    if calls <= 0:
        return 0.0
    lam, mu, theta = calls / interval_sec, 1 / aht, 1 / patience
    probs = [1.0]
    for k in range(1, agents + max_queue + 1):
        death = min(k, agents) * mu + max(k - agents, 0) * theta
        probs.append(probs[-1] * lam / death)
    p = np.array(probs)
    p /= p.sum()
    queue = np.maximum(np.arange(len(p)) - agents, 0)
    return float(theta * (queue * p).sum() / lam)


def evaluate_plan(demand, staffing_factor, licensed_share, a=ASSUMPTIONS):
    # staffing_factor = agents on phones / workload, licensed_share = % of agents licensed
    # investment calls only go to licensed agents
    sec = a["interval_minutes"] * 60
    hrs = a["interval_minutes"] / 60
    tot_calls = answered_fast = abandoned = 0.0
    phone_hours = lic_hours = eve_hours = 0.0
    blocks_below_target = 0

    for row in demand.itertuples(index=False):
        load_g = row.calls_general * a["aht_general_sec"] / sec
        load_i = row.calls_investment * a["aht_investment_sec"] / sec
        n = max(a["min_agents_per_block"], math.ceil(staffing_factor * (load_g + load_i)))
        n_lic = min(n - 1, max(1, round(n * licensed_share)))
        n_gen = n - n_lic

        sl_g = erlang_c_service_level(row.calls_general, a["aht_general_sec"], n_gen,
                                      a["sl_threshold_sec"], sec)
        sl_i = erlang_c_service_level(row.calls_investment, a["aht_investment_sec"], n_lic,
                                      a["sl_threshold_sec"], sec)
        ab_g = erlang_a_abandon_rate(row.calls_general, a["aht_general_sec"], n_gen,
                                     a["mean_patience_sec"], sec)
        ab_i = erlang_a_abandon_rate(row.calls_investment, a["aht_investment_sec"], n_lic,
                                     a["mean_patience_sec"], sec)

        fast = sl_g * row.calls_general + sl_i * row.calls_investment
        answered_fast += fast
        abandoned += ab_g * row.calls_general + ab_i * row.calls_investment
        tot_calls += row.calls_total
        if row.calls_total and fast / row.calls_total < a["sl_target"]:
            blocks_below_target += 1

        phone_hours += n * hrs
        lic_hours += n_lic * hrs
        if row.is_evening:
            eve_hours += n * hrs

    # paid hours include shrinkage
    paid = phone_hours / (1 - a["shrinkage"])
    lic_paid = lic_hours / (1 - a["shrinkage"])
    eve_paid = eve_hours / (1 - a["shrinkage"])
    capacity = a["trained_headcount"] * a["hours_per_agent_week"]
    overtime = max(0.0, paid - capacity)

    w = a["base_wage"]
    cost = (paid * w
            + eve_paid * w * a["evening_differential"]
            + lic_paid * a["licensed_premium"]
            + overtime * w * (a["overtime_multiplier"] - 1))

    return {
        "staffing_factor": round(staffing_factor, 4),
        "licensed_share": round(licensed_share, 4),
        "weekly_cost": round(cost, 2),
        "service_level": round(answered_fast / tot_calls, 4),
        "abandon_rate": round(abandoned / tot_calls, 4),
        "paid_hours": round(paid, 1),
        "overtime_hours": round(overtime, 1),
        "avg_agents_on_phones": round(phone_hours / (len(demand) * hrs), 1),
        "blocks_below_80pct": blocks_below_target,
    }


def main():
    rng = np.random.default_rng(SEED)
    a = ASSUMPTIONS

    demand = build_demand(rng)
    demand.to_csv(DATA_DIR / "interval_demand.csv", index=False)

    # random plans across the decision space
    sf = rng.uniform(*a["staffing_factor_range"], a["n_plans"])
    ls = rng.uniform(*a["licensed_share_range"], a["n_plans"])
    plans = [evaluate_plan(demand, f, s) for f, s in zip(sf, ls)]
    df = pd.DataFrame(plans)
    df.insert(0, "plan_id", [f"P{i:03d}" for i in range(1, len(df) + 1)])
    df.to_csv(DATA_DIR / "staffing_plans.csv", index=False)

    print(f"demand: {len(demand)} blocks, {demand.calls_total.sum():,} calls/week")
    print(f"plans: {len(df)} -> data/staffing_plans.csv")


if __name__ == "__main__":
    main()
