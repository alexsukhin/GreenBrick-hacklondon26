"""Made-up data, so the whole app can be tried without any keys.

None of it is a real home, street or application. The two sample clients answer the
same calls as the real ones, from JSON files in the shape the real services return.
"""

import json
from pathlib import Path

from .area import related
from .certificates import CertificateClient
from .home import Home

# No real postcode starts with ZZ.
SAMPLE_POSTCODE = "ZZ1 1ZZ"


def _load(name: str) -> dict:
    return json.loads((Path(__file__).parent / name).read_text(encoding="utf-8"))


class NotSetUp(Exception):
    """There is no token, and this is not the sample postcode."""


class SampleCertificates(CertificateClient):
    """Stands in for the certificate service when there is no token. Makes no requests."""

    sample = True

    def __init__(self):
        self._data = _load("sample_certificates.json")

    async def close(self) -> None:
        pass

    async def _get(self, path: str, params: dict) -> dict | list | None:
        if "postcode" in params:
            if params["postcode"] != SAMPLE_POSTCODE:
                raise NotSetUp
            return self._data["search"]
        return self._data["certificates"].get(params["certificate_number"])

    async def home(self, number: str) -> Home | None:
        home = await super().home(number)
        return home and home.model_copy(update={"origin": "sample"})


class SamplePlanning:
    """Made-up applications near the example homes. `place` names the example."""

    sample = True

    def __init__(self):
        self._data = _load("sample_planning.json")

    async def nearby(self, client: None, place: dict) -> list[dict] | None:
        return related(self._data[place["example"]]["applications"])

    def streets(self, example: str) -> dict:
        """The invented streets, and where the example home is on them."""
        return {key: self._data[example][key] for key in ("streets", "home")}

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
