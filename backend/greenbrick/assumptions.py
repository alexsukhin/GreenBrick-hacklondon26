"""Every constant the calculator uses, with where it came from.

Each estimate is a (low, mid, high) range. `kind` is "published" when the middle
figure comes from the linked source, and "assumption" when it is our judgement.
"""

from dataclasses import dataclass
from datetime import date

YEARS = 20  # period used for "over 20 years"

# Every link was opened and checked against the figures below on CHECKED.
CHECKED = date(2026, 12, 16)

OFGEM = "https://www.ofgem.gov.uk/your-energy-supply/your-energy-bill/energy-price-cap-unit-rates-and-standing-charges"
SAP = "https://files.bregroup.com/SAP/SAP%2010.2-17-03-2022.pdf"
BUS = "https://www.gov.uk/apply-boiler-upgrade-scheme/what-you-can-get"
BUS_COSTS = "https://www.gov.uk/government/statistics/boiler-upgrade-scheme-statistics-october-2026"
SOLAR_COSTS = "https://www.gov.uk/government/statistics/solar-pv-cost-data"
BATTERY_COSTS = "https://www.gov.uk/government/statistics/mcs-certified-domestic-battery-installation-statistics"
CATAPULT = "https://esc-production-2021.s3.eu-west-2.amazonaws.com/wp-content/uploads/2024/12/18083511/EoH-Project-Summary-Report.pdf"
NATIONWIDE = "https://www.nationwide.co.uk/media/hpi/reports/energy-efficiency-ratings-have-limited-impact-on-owner-occupied-house-prices-despite-increased-interest-in-going-green"
VIESSMANN = "https://www.viessmann.co.uk/en/heating-advice/boilers/how-much-co2-does-tree-absorb.html"
RENTED = "https://www.gov.uk/government/consultations/improving-the-energy-performance-of-privately-rented-homes-2025-update"
EPC_ACCURACY = "https://assets.publishing.service.gov.uk/media/6a0d8ffeb1dfdb3c06e90632/EPC-accuracy-report.pdf"


@dataclass(frozen=True)
class Prices:
    start: date
    end: date
    electricity: float  # £ per kWh
    gas: float


# Ofgem price cap, average direct debit rates including VAT. This is the only place to
# change prices: add a row each quarter. The page picks the row for today's date, and
# says the prices are out of date once the last row has ended.
PRICE_CAPS = [
    Prices(date(2026, 10, 1), date(2026, 12, 31), 0.2632, 0.0797),
    Prices(date(2027, 1, 1), date(2027, 3, 31), 0.3269, 0.1096),
]


def prices_for(day: date) -> Prices:
    """The cap in force on `day`, or the nearest one we hold."""
    for cap in PRICE_CAPS:
        if day <= cap.end:
            return cap
    return PRICE_CAPS[-1]


EXPORT_PRICE = (0.04, 0.12, 0.15)  # £ per kWh sold to the grid; tariffs vary
BOILER_EFFICIENCY = 0.85
HEAT_PUMP_EFFICIENCY = (2.55, 2.78, 3.05)  # median and middle half of 428 homes
SOLAR_KWH = (2800, 3200, 3600)
SOLAR_USED_AT_HOME = (0.25, 0.35, 0.45)
SOLAR_USED_WITH_BATTERY = (0.55, 0.65, 0.75)

# Share of the energy a certificate predicts that homes really use (figure 4 of the
# government's accuracy report). A and B use slightly more, so they are left at 1.
REAL_HEAT_SHARE = {"A": 1.0, "B": 1.0, "C": 0.92, "D": 0.81, "E": 0.65, "F": 0.51, "G": 0.51}

# SAP 10.2, table 12 and section 13. Used only to estimate the rating and carbon.
SAP_DEFLATOR = 0.36
SAP_GAS, SAP_ELECTRICITY, SAP_EXPORT, SAP_GAS_STANDING = 0.0364, 0.1649, 0.0559, 92.0
CO2_GAS, CO2_ELECTRICITY = 0.210, 0.136  # kg per kWh

# Used only when there is no certificate.
WATER_HEAT_KWH = 2000
LIGHTS_AND_PUMPS_KWH = 300

# Nationwide, owner-occupied homes in England, compared with band D.
VALUE_PREMIUM = {"A": 0.016, "B": 0.016, "C": 0.0, "D": 0.0, "E": 0.0, "F": -0.014, "G": -0.014}


@dataclass(frozen=True)
class Upgrade:
    key: str
    name: str
    cost: tuple[int, int, int]
    cost_kind: str
    source: str
    source_url: str
    life: int  # years before it needs replacing (assumption)
    upkeep: float  # £ per year (assumption)
    heat_cut: tuple[float, float, float] = (0, 0, 0)  # share of space heating
    note: str = ""


# In the order the work should be done: keep heat in, then change the heating,
# then generate and store electricity.
UPGRADES = {
    u.key: u
    for u in [
        Upgrade("insulation", "Loft insulation", (800, 1000, 1200), "published",
                "Uswitch, £800 to £1,200 fitted",
                "https://www.uswitch.com/gas-electricity/guides/which-home-improvements-actually-work/",
                40, 0, (0.05, 0.12, 0.20), "To 270 mm, starting from little or none."),
        Upgrade("cladding", "Outside wall insulation", (12000, 15000, 20000), "published",
                "energycrisis.org.uk, about £15,000 for a 3-bed semi. The range is ours",
                "https://www.energycrisis.org.uk/external-wall-insulation",
                35, 0, (0.15, 0.25, 0.35), "For solid walls. Often needs planning permission."),
        Upgrade("windows", "New windows", (5200, 7500, 9900), "published",
                "Federation of Master Builders, 8 to 10 uPVC windows with fitting",
                "https://fmb.org.uk/homepicks/windows/cost-to-double-glaze-three-bed-house",
                20, 0, (0.05, 0.10, 0.14), "Single to double glazing, whole house."),
        Upgrade("heat_pump", "Heat pump", (3200, 5300, 8000), "published",
                "Government grant scheme figures, July to September 2026: middle cost £12,826, less the £7,500 grant",
                BUS_COSTS, 20, 50, note="Cost is after the £7,500 Boiler Upgrade Scheme grant."),
        Upgrade("solar", "Solar panels", (6000, 7400, 9500), "published",
                "Government figures for 2025/26: £2,109 per kW on existing homes, times 3.5 kW. The range is ours",
                SOLAR_COSTS, 25, 40, note="About 3.5 kW on an unshaded roof."),
        Upgrade("battery", "Home battery", (4500, 6500, 8700), "published",
                "Government figures for 2025/26: £1,300 per kWh for small batteries, times 5 kWh. The range is ours",
                BATTERY_COSTS, 12, 0, note="Counted only when it stores your own solar power."),
        Upgrade("loft_conversion", "Loft conversion", (27500, 50000, 75000), "published",
                "HomeOwners Alliance, from rooflights only to a bungalow loft",
                "https://hoa.org.uk/advice/guides-for-homeowners/for-owners/loft-conversion-costs/", 50, 0,
                note="Adds space. It is not an energy saving."),
        Upgrade("ev_charger", "Car charger", (800, 1050, 1500), "published",
                "Octopus, £800 to £1,300 fitted, or more for a tricky job",
                "https://octopusev.com/ev-hub/cost-of-installing-ev-charger", 10, 0,
                note="Saves on driving, not on heating the home, so no saving is counted."),
    ]
}

TREE_KG = 21  # carbon dioxide one fully grown tree takes in each year

METHOD = [
    ("Energy prices", "Ofgem price cap, average direct debit rates. Standing charges are left out.", OFGEM, "published"),
    ("Energy rating", "SAP 10.2 rating formula and fuel prices. A real assessor measures far more than this.", SAP, "published"),
    ("Carbon", "SAP 10.2, table 12: gas 0.210 and electricity 0.136 kg per kWh.", SAP, "published"),
    ("Tree comparison", "About 21 kg of carbon dioxide a year for one fully grown tree, from Viessmann, a heating company. Young trees take in far less, so this is only a rough comparison.", VIESSMANN, "published"),
    ("Energy saved", "The gas and electricity you would no longer buy for heating and hot water, plus solar power used at home.", None, "assumption"),
    ("Heat pump performance", "2.78 units of heat per unit of electricity, the median of 428 homes in a government trial.", CATAPULT, "published"),
    ("Heat pump grant", "£7,500 in England and Wales, if the home qualifies.", BUS, "published"),
    ("Home value", "A or B is worth 1.6% more than D, F or G 1.4% less, C and E about the same.", NATIONWIDE, "published"),
    ("Rating C in rented homes", "Privately rented homes in England and Wales must meet a standard equivalent to C by 1 October 2030.", RENTED, "published"),
    ("Real energy use", "Homes use less than certificates predict: 8% less in C, 19% in D, 35% in E and 49% in F and G.", EPC_ACCURACY, "published"),
    ("Heat saved by insulation and windows", "From your certificate where it gives a figure. Otherwise a figure for a typical home.", None, "assumption"),
    ("Solar power", "3,200 kWh a year. 35% is used at home, or 65% with a battery. The rest is sold at 12p per kWh.", None, "assumption"),
    ("Upkeep and replacement", "Heat pump £50 and solar £40 a year. Batteries are replaced after 12 years.", None, "assumption"),
]
