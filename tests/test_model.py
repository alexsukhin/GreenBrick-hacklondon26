from datetime import date
from itertools import combinations

import pytest

from greenbrick import assumptions as a
from greenbrick import model
from greenbrick.home import Home
from greenbrick.rating import band, cost_from_score, score_from_cost
from greenbrick.samples import SAMPLES

TODAY = date(2026, 12, 16)
PRICES = a.prices_for(TODAY)
TERRACE, SEMI, BUNGALOW = SAMPLES["terrace"], SAMPLES["semi"], SAMPLES["bungalow"]


def saving(home, *chosen):
    return model.totals(home, set(chosen), PRICES)["bill_saving"][model.MID]


@pytest.mark.parametrize("score", [10, 30, 43, 44, 55, 69, 92])
def test_rating_formula_reverses(score):
    assert score_from_cost(cost_from_score(score, 90), 90) == pytest.approx(score, abs=0.3)


def test_band_edges():
    assert [band(s) for s in (92, 91, 81, 69, 68, 55, 54, 39, 21, 20)] == list("ABBCDDEEFG")


def test_upgrades_are_not_counted_twice():
    together = saving(TERRACE, "cladding", "insulation", "windows")
    apart = sum(saving(TERRACE, k) for k in ("cladding", "insulation", "windows"))
    assert 0 < together < apart


def test_battery_needs_solar():
    assert saving(TERRACE, "battery") == 0
    assert saving(TERRACE, "solar", "battery") > saving(TERRACE, "solar")


def test_loft_conversion_and_charger_claim_no_energy_saving():
    assert saving(TERRACE, "loft_conversion", "ev_charger") == 0


def test_heat_pump_helps_electric_homes_far_more_than_gas_homes():
    assert saving(BUNGALOW, "heat_pump") > 500
    assert abs(saving(SEMI, "heat_pump")) < 100


def test_chosen_rows_add_up_to_the_total():
    out = model.report(TERRACE, 50_000, "money", ["insulation", "windows", "solar", "battery"], TODAY)
    rows = sum(r["bill_saving_mid"] for r in out["rows"] if r["chosen"])
    assert rows == pytest.approx(out["totals"]["bill_saving"][model.MID])
    for name in ("energy_saving", "carbon_saving"):
        rows = sum(r[name] for r in out["rows"] if r["chosen"])
        assert rows == pytest.approx(out["totals"][name][model.MID])


def test_energy_saved_matches_the_bill_on_a_gas_home():
    out = model.totals(TERRACE, {"insulation"}, PRICES)
    assert out["energy_saving"][model.MID] * PRICES.gas == pytest.approx(out["bill_saving"][model.MID])


def test_solar_energy_counts_only_what_the_home_uses():
    used = model.totals(SEMI, {"solar"}, PRICES)["energy_saving"][model.MID]
    assert used == pytest.approx(a.SOLAR_KWH[model.MID] * a.SOLAR_USED_AT_HOME[model.MID])


def test_tree_comparison_uses_the_published_figure():
    out = model.report(TERRACE, 15_000, "money", None, TODAY)
    assert out["trees"] == round(out["totals"]["carbon_saving"][model.MID] / 21)
    assert any(note["name"] == "Tree comparison" and note["url"] for note in out["method"])
    assert model.report(TERRACE, 15_000, "money", [], TODAY)["trees"] == 0


@pytest.mark.parametrize("home", SAMPLES.values(), ids=SAMPLES)
@pytest.mark.parametrize("budget", [0, 1000, 8000, 20_000, 60_000])
def test_best_set_beats_every_other_set_in_budget(home, budget):
    best = model.best_set(home, budget, "money", PRICES)
    top = model.totals(home, best, PRICES)["net_mid"]
    assert sum(a.UPGRADES[k].cost[1] for k in best) <= budget
    for size in range(4):
        for combo in combinations(model.available(home), size):
            if sum(a.UPGRADES[k].cost[1] for k in combo) <= budget:
                assert model.totals(home, set(combo), PRICES)["net_mid"] <= top + 0.01


def test_band_c_goal_is_the_cheapest_way_there():
    best = model.best_set(SEMI, 60_000, "band_c", PRICES)
    assert band(model.rating_after(SEMI, best, model.MID, PRICES)) in "ABC"


def test_nothing_is_recommended_when_nothing_fits():
    out = model.report(TERRACE, 100, "money", None, TODAY)
    assert out["nothing_fits"] and out["best"] == [] and out["totals"]["cost"] == [0, 0, 0]


def test_finished_upgrades_are_never_offered():
    out = model.report(SEMI, 60_000, "carbon", ["windows"], TODAY)
    assert "windows" not in out["best"] and out["totals"]["cost"][1] == 0


def test_missing_value_stays_missing():
    home = Home(band="D", floor_area=80, heating="gas")
    assert model.report(home, 10_000, "money", None, TODAY)["value_change"] is None


def test_old_prices_are_flagged():
    assert a.prices_for(date(2026, 12, 31)).gas == 0.0797
    assert a.prices_for(date(2027, 1, 1)).gas == 0.1096
    assert not model.report(SEMI, 0, "money", None, TODAY)["prices"]["out_of_date"]
    assert model.report(SEMI, 0, "money", None, date(2027, 6, 1))["prices"]["out_of_date"]


def test_price_rows_follow_on_without_gaps():
    for before, after in zip(a.PRICE_CAPS, a.PRICE_CAPS[1:]):
        assert (after.start - before.end).days == 1


def test_every_cost_has_a_source():
    assert all(u.source and u.source_url.startswith("https://") for u in a.UPGRADES.values())


def test_ranges_run_low_to_high():
    for home in SAMPLES.values():
        for row in model.report(home, 30_000, "money", None, TODAY)["rows"]:
            if not row["done"]:
                assert row["bill_saving"] == sorted(row["bill_saving"])
                assert list(row["cost"]) == sorted(row["cost"])
