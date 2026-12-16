"""Every constant the calculator uses, with where it came from.

Each estimate is a (low, mid, high) range. `kind` is "published" when the middle
figure comes from the linked source, and "assumption" when it is our judgement.
"""

from dataclasses import dataclass
from datetime import date

YEARS = 20  # period used for "over 20 years"

OFGEM = "https://www.ofgem.gov.uk/your-energy-supply/your-energy-bill/energy-price-cap-unit-rates-and-standing-charges"
SAP = "https://files.bregroup.com/SAP/SAP%2010.2-17-03-2022.pdf"
EST = "https://energysavingtrust.org.uk/retrofit-explained/"
USWITCH = "https://www.uswitch.com/gas-electricity/guides/which-home-improvements-actually-work/"
BUS = "https://www.gov.uk/apply-boiler-upgrade-scheme/what-you-can-get"
CATAPULT = "https://esc-production-2021.s3.eu-west-2.amazonaws.com/wp-content/uploads/2024/12/18083511/EoH-Project-Summary-Report.pdf"
NATIONWIDE = "https://www.nationwide.co.uk/media/hpi/reports/energy-efficiency-ratings-have-limited-impact-on-owner-occupied-house-prices-despite-increased-interest-in-going-green"
EPC_GAP = "https://doi.org/10.1016/j.enbuild.2023.113024"


@dataclass(frozen=True)
class Prices:
    start: date
    end: date
    electricity: float  # £ per kWh
    gas: float


# Ofgem price cap, average direct debit rates. Add a row each quarter.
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

# Share of the heat a certificate predicts that homes really use. Certificates
# over-predict, and more so for poor ratings.
REAL_HEAT_SHARE = {"A": 1.0, "B": 1.0, "C": 0.93, "D": 0.86, "E": 0.77, "F": 0.67, "G": 0.67}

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
        Upgrade("insulation", "Loft insulation", (600, 750, 900), "published",
                "Energy Saving Trust", EST, 40, 0, (0.05, 0.12, 0.20),
                "To 270 mm, starting from little or none."),
        Upgrade("cladding", "Outside wall insulation", (12000, 15000, 20000), "published",
                "energycrisis.org.uk", "https://www.energycrisis.org.uk/external-wall-insulation",
                35, 0, (0.15, 0.25, 0.35), "For solid walls. Often needs planning permission."),
        Upgrade("windows", "New windows", (5500, 8500, 12000), "assumption",
                "Between two published guides", USWITCH, 20, 0, (0.05, 0.10, 0.14),
                "Single to double glazing, whole house."),
        Upgrade("heat_pump", "Heat pump", (2500, 4500, 7500), "published",
                "Energy Saving Trust, less the £7,500 grant", EST, 20, 50,
                note="Cost is after the £7,500 Boiler Upgrade Scheme grant."),
        Upgrade("solar", "Solar panels", (6000, 7600, 9500), "published",
                "Energy Saving Trust", EST, 25, 40, note="About 3.5 kW on an unshaded roof."),
        Upgrade("battery", "Home battery", (3500, 5500, 8000), "assumption",
                "Between published guides", USWITCH, 12, 0,
                note="Counted only when it stores your own solar power."),
        Upgrade("loft_conversion", "Loft conversion", (20000, 45000, 75000), "assumption",
                "Trade price guides, very wide range", "https://www.bestbuilders.co.uk/guides/costs", 50, 0,
                note="Adds space. It is not an energy saving."),
        Upgrade("ev_charger", "Car charger", (800, 1050, 1500), "assumption",
                "Trade price guides", "https://www.bestbuilders.co.uk/guides/costs", 10, 0,
                note="Saves on driving, not on heating the home, so no saving is counted."),
    ]
}

METHOD = [
    ("Energy prices", "Ofgem price cap, average direct debit rates. Standing charges are left out.", OFGEM, "published"),
    ("Energy rating", "SAP 10.2 rating formula and fuel prices. A real assessor measures far more than this.", SAP, "published"),
    ("Carbon", "SAP 10.2, table 12: gas 0.210 and electricity 0.136 kg per kWh.", SAP, "published"),
    ("Heat pump performance", "2.78 units of heat per unit of electricity, the median of 428 homes in a government trial.", CATAPULT, "published"),
    ("Heat pump grant", "£7,500 in England and Wales, if the home qualifies.", BUS, "published"),
    ("Home value", "Nationwide: A or B is worth 1.6% more than D, F or G 1.4% less, C and E about the same.", NATIONWIDE, "published"),
    ("Real heat use", "Certificates predict more heat than homes use, up to about 50% more for F and G. We scale the bands between.", EPC_GAP, "assumption"),
    ("Heat saved by insulation and windows", "From your certificate where it gives a figure. Otherwise a figure for a typical home.", None, "assumption"),
    ("Solar power used at home", "35%, or 65% with a battery. The rest is sold at 12p per kWh.", None, "assumption"),
    ("Upkeep and replacement", "Heat pump £50 and solar £40 a year. Batteries are replaced after 12 years.", None, "assumption"),
]
