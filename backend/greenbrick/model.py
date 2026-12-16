"""Works out what a set of upgrades does to one home.

Upgrades act on what the earlier ones left behind, so two measures that save the
same heat are never counted twice.
"""

from dataclasses import dataclass
from datetime import date
from itertools import combinations

from . import assumptions as a
from .home import Home
from .rating import band, band_middle, cost_from_score, score_from_cost

LOW, MID, HIGH = 0, 1, 2
ORDER = list(a.UPGRADES)


@dataclass(frozen=True)
class Outcome:
    bill: float  # £ a year, for heating, hot water and solar only
    carbon: float  # kg a year
    energy: float  # kWh of gas and electricity bought a year, for the same things
    sap_cost: float  # £ a year at SAP prices, for the rating


def heat_demand(home: Home) -> tuple[float, float]:
    """Space and water heat in kWh a year, as a certificate would state it."""
    if home.space_heat is not None and home.water_heat is not None:
        return home.space_heat, home.water_heat
    # No certificate: find the heat that would produce this rating.
    score = home.score or band_middle(home.band)
    cost = cost_from_score(score, home.floor_area) - a.LIGHTS_AND_PUMPS_KWH * a.SAP_ELECTRICITY
    if home.heating == "gas":
        heat = (cost - a.SAP_GAS_STANDING) / a.SAP_GAS * a.BOILER_EFFICIENCY
    elif home.heating == "electric":
        heat = cost / a.SAP_ELECTRICITY
    else:
        heat = cost / a.SAP_ELECTRICITY * a.HEAT_PUMP_EFFICIENCY[MID]
    water = min(a.WATER_HEAT_KWH, max(heat, 0))
    return max(heat - water, 0), water


def run(home: Home, chosen: set[str], case: int, prices: a.Prices) -> Outcome:
    """Energy use with the chosen upgrades in place. `case` picks low, mid or high savings."""
    space, water = heat_demand(home)
    start = space
    for key in ("insulation", "cladding", "windows"):
        if key not in chosen:
            continue
        stated = home.heat_savings.get(key)
        share = stated / start if stated and start else a.UPGRADES[key].heat_cut[case]
        space *= 1 - min(share, 0.6)

    heat = space + water
    real_heat = heat * a.REAL_HEAT_SHARE[home.band]

    pump = "heat_pump" in chosen or home.heating == "heat_pump"
    # A home that already has a pump keeps the middle figure, so it isn't a saving.
    efficiency = a.HEAT_PUMP_EFFICIENCY[case if home.heating != "heat_pump" else MID]
    if pump:
        unit, sap_unit, co2, standing = prices.electricity, a.SAP_ELECTRICITY, a.CO2_ELECTRICITY, 0.0
    elif home.heating == "gas":
        unit, sap_unit, co2, standing = prices.gas, a.SAP_GAS, a.CO2_GAS, a.SAP_GAS_STANDING
        efficiency = a.BOILER_EFFICIENCY
    else:
        unit, sap_unit, co2, standing = prices.electricity, a.SAP_ELECTRICITY, a.CO2_ELECTRICITY, 0.0
        efficiency = 1.0

    energy = real_heat / efficiency
    bill = energy * unit
    carbon = energy * co2
    sap_cost = heat / efficiency * sap_unit + standing

    if "solar" in chosen:
        made = a.SOLAR_KWH[case]
        used = (a.SOLAR_USED_WITH_BATTERY if "battery" in chosen else a.SOLAR_USED_AT_HOME)[case]
        bill -= made * (used * prices.electricity + (1 - used) * a.EXPORT_PRICE[case])
        carbon -= made * a.CO2_ELECTRICITY
        energy -= made * used
        sap_cost -= made * (used * a.SAP_ELECTRICITY + (1 - used) * a.SAP_EXPORT)
    return Outcome(bill, carbon, energy, sap_cost)


def rating_after(home: Home, chosen: set[str], case: int, prices: a.Prices) -> float:
    score = home.score or band_middle(home.band)
    before, after = run(home, set(), case, prices), run(home, chosen, case, prices)
    cost = cost_from_score(score, home.floor_area) + after.sap_cost - before.sap_cost
    return min(100.0, score_from_cost(max(cost, 1.0), home.floor_area))


def totals(home: Home, chosen: set[str], prices: a.Prices) -> dict:
    """Cost, yearly saving and 20-year result, each as a low/mid/high range."""
    items = [a.UPGRADES[k] for k in ORDER if k in chosen]
    upkeep = sum(u.upkeep for u in items)
    cost = [sum(u.cost[c] for u in items) for c in (LOW, MID, HIGH)]
    bills, carbon, energy = [], [], []
    for case in (LOW, MID, HIGH):
        before, after = run(home, set(), case, prices), run(home, chosen, case, prices)
        bills.append(before.bill - after.bill)
        carbon.append(before.carbon - after.carbon)
        energy.append(before.energy - after.energy)
    # Anything that wears out inside the period is bought again in proportion.
    owned = [sum(u.cost[c] * max(1, a.YEARS / u.life) for u in items) for c in (LOW, MID, HIGH)]
    net = [(bills[c] - upkeep) * a.YEARS - owned[HIGH - c] for c in (LOW, MID, HIGH)]
    yearly = bills[MID] - upkeep
    return {
        "cost": cost,
        "bill_saving": sorted(bills),
        "carbon_saving": sorted(carbon),
        "energy_saving": sorted(energy),
        "net": sorted(net),
        "net_mid": net[MID],
        "payback_years": cost[MID] / yearly if cost[MID] and yearly > 0 else None,
    }


def available(home: Home) -> list[str]:
    return [k for k in ORDER if k not in home.already_done]


def best_set(home: Home, budget: float, goal: str, prices: a.Prices) -> set[str]:
    """Try every combination (256 at most) that fits the budget at mid cost.

    Returns an empty set when nothing meets the goal, rather than the least bad option.
    """
    options = available(home)
    best: set[str] = set()
    best_rank = None
    start = run(home, set(), MID, prices)
    for size in range(1, len(options) + 1):
        for combo in combinations(options, size):
            items = [a.UPGRADES[k] for k in combo]
            cost = sum(u.cost[MID] for u in items)
            if cost > budget:
                continue
            chosen = set(combo)
            if goal == "carbon":
                gain = start.carbon - run(home, chosen, MID, prices).carbon
                rank = (round(gain, 3), -cost)
                worth = gain > 0
            elif goal == "band_c":
                rank = (-cost, totals(home, chosen, prices)["net_mid"])
                worth = band(rating_after(home, chosen, MID, prices)) in "ABC"
            else:
                after = run(home, chosen, MID, prices)
                owned = sum(u.cost[MID] * max(1, a.YEARS / u.life) for u in items)
                net = (start.bill - after.bill - sum(u.upkeep for u in items)) * a.YEARS - owned
                rank = (round(net, 2), -cost)
                worth = net > 0
            if worth and (best_rank is None or rank > best_rank):
                best, best_rank = chosen, rank
    return best


def value_change(home: Home, new_band: str) -> float | None:
    if home.value is None:
        return None
    return home.value * (a.VALUE_PREMIUM[new_band] - a.VALUE_PREMIUM[home.band])


def report(home: Home, budget: float, goal: str, chosen: list[str] | None, today: date) -> dict:
    prices = a.prices_for(today)
    best = best_set(home, budget, goal, prices)
    open_options = set(available(home))
    picked = best if chosen is None else set(chosen) & open_options

    rows, so_far = [], set()
    for key in ORDER:
        u = a.UPGRADES[key]
        row = {
            "key": key, "name": u.name, "note": u.note, "source": u.source,
            "source_url": u.source_url, "cost_kind": u.cost_kind,
            "done": home.already_done.get(key), "chosen": key in picked, "best": key in best,
            "stated": key in home.heat_savings,
        }
        if not row["done"]:
            # Chosen rows add up to the total. Others show what adding them would do.
            base = so_far if key in picked else picked
            t0, t1 = totals(home, base, prices), totals(home, base | {key}, prices)
            row["cost"] = u.cost
            row["bill_saving"] = sorted(
                t1["bill_saving"][c] - t0["bill_saving"][c] for c in (LOW, MID, HIGH))
            row["bill_saving_mid"] = t1["bill_saving"][MID] - t0["bill_saving"][MID]
            row["energy_saving"] = t1["energy_saving"][MID] - t0["energy_saving"][MID]
            row["carbon_saving"] = t1["carbon_saving"][MID] - t0["carbon_saving"][MID]
            row["net"] = t1["net_mid"] - t0["net_mid"]
            if key in picked:
                so_far = so_far | {key}
        rows.append(row)

    scores = sorted(rating_after(home, picked, c, prices) for c in (LOW, MID, HIGH))
    start_score = home.score or band_middle(home.band)
    if not picked:
        scores = [float(start_score)] * 3
    new_band = band(scores[MID])
    summary = totals(home, picked, prices)
    now = run(home, set(), MID, prices)
    return {
        "goal": goal,
        "is_best": picked == best,
        "nothing_fits": not best,
        "best": [k for k in ORDER if k in best],
        "rows": rows,
        "totals": summary,
        "now": {"energy": now.energy, "carbon": now.carbon},
        "trees": max(0, round(summary["carbon_saving"][MID] / a.TREE_KG)),
        "budget": budget,
        "over_budget": max(0, summary["cost"][MID] - budget),
        "rating": {
            "now": home.band, "after": new_band, "after_low": band(scores[LOW]), "after_high": band(scores[HIGH]),
        },
        "value_change": value_change(home, new_band),
        "prices": {"electricity": prices.electricity, "gas": prices.gas,
                   "from": prices.start.isoformat(), "to": prices.end.isoformat(),
                   "out_of_date": today > prices.end},
        "checked": a.CHECKED.isoformat(),
        "years": a.YEARS,
        "method": [dict(zip(("name", "text", "url", "kind"), m)) for m in a.METHOD],
    }
