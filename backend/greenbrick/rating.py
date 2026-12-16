"""SAP 10.2 section 13: the link between yearly energy cost and the A to G rating."""

from math import log10

from . import assumptions as a

FLOORS = [("A", 92), ("B", 81), ("C", 69), ("D", 55), ("E", 39), ("F", 21), ("G", 1)]


def band(score: float) -> str:
    return next((name for name, floor in FLOORS if round(score) >= floor), "G")


def band_middle(name: str) -> int:
    top = 100
    for other, floor in FLOORS:
        if other == name:
            return (top + floor) // 2
        top = floor - 1
    raise ValueError(name)


def score_from_cost(cost: float, area: float) -> float:
    ecf = a.SAP_DEFLATOR * cost / (area + 45)
    score = 108.8 - 120.5 * log10(ecf) if ecf >= 3.5 else 100 - 16.21 * ecf
    return max(1.0, score)


def cost_from_score(score: float, area: float) -> float:
    ecf = (100 - score) / 16.21
    if ecf >= 3.5:
        ecf = 10 ** ((108.8 - score) / 120.5)
    return ecf * (area + 45) / a.SAP_DEFLATOR
