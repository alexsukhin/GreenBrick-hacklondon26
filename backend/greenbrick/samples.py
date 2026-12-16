"""Invented homes, so the app works without any keys. They are not real addresses."""

from .home import Home

_solid = "Cavity walls, so this does not apply"

SAMPLES = {
    "terrace": Home(label="1890s terrace", origin="example", band="E", score=48, floor_area=92,
                    heating="gas", value=520_000),
    "semi": Home(label="1930s semi", origin="example", band="D", score=61, floor_area=88,
                 heating="gas", value=340_000,
                 already_done={"windows": "Already double glazed", "cladding": _solid}),
    "bungalow": Home(label="1970s bungalow", origin="example", band="F", score=34, floor_area=64,
                     heating="electric", value=260_000,
                     already_done={"windows": "Already double glazed", "cladding": _solid}),
}

DETAILS = {
    "terrace": "92 m², gas boiler, solid brick walls, single glazing",
    "semi": "88 m², gas boiler, cavity walls, double glazing",
    "bungalow": "64 m², electric storage heaters, double glazing",
}
