from typing import Literal

from pydantic import BaseModel, Field

Band = Literal["A", "B", "C", "D", "E", "F", "G"]
Heating = Literal["gas", "electric", "heat_pump"]


class Home(BaseModel):
    """What we know about a home. Anything missing stays None and is shown as missing."""

    label: str = Field(default="Your home", max_length=200)
    origin: Literal["example", "entered", "certificate", "sample"] = "entered"
    band: Band
    score: int | None = Field(default=None, ge=1, le=100)
    floor_area: float = Field(gt=10, le=1000)
    heating: Heating
    space_heat: float | None = Field(default=None, ge=0, le=200_000)
    water_heat: float | None = Field(default=None, ge=0, le=50_000)
    # Heat each measure would save, in kWh a year, when a certificate states it.
    heat_savings: dict[str, float] = {}
    already_done: dict[str, str] = {}
    value: float | None = Field(default=None, gt=0, le=50_000_000)
    certificate_date: str | None = None
    looks_like: Literal["terrace", "semi", "bungalow"] | None = None  # picks the drawing
