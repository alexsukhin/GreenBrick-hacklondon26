"""Energy certificates from the government's "Get energy performance of buildings data" API.

Written from its public documentation and published JSON samples. It has NOT been
run against the live service, because that needs a personal token.
https://get-energy-performance-data.communities.gov.uk/api-technical-documentation
"""

import re

import httpx

from .home import Home

BASE_URL = "https://api.get-energy-performance-data.communities.gov.uk"

LOOKS = (("bungalow", "bungalow"), ("terrace", "terrace"), ("detached", "semi"))


class LookupFailed(Exception):
    """The service could not answer. The message is safe to show to a visitor."""


class CertificateClient:
    sample = False

    def __init__(self, token: str, transport: httpx.AsyncBaseTransport | None = None):
        self._client = httpx.AsyncClient(
            base_url=BASE_URL, timeout=8, transport=transport,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, params: dict) -> dict | list | None:
        try:
            response = await self._client.get(path, params=params)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()["data"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise LookupFailed("The certificate service did not answer. "
                               "You can enter your details instead.") from error

    async def search(self, postcode: str) -> list[dict]:
        """The newest certificate for each address. The visitor picks theirs; we never guess."""
        rows = await self._get("/api/domestic/search", {"postcode": postcode}) or []
        newest: dict[str, dict] = {}
        for row in rows:
            lines = (row.get(f"addressLine{n}") for n in range(1, 5))
            address = ", ".join(line for line in lines if line)
            found = {
                "number": row["certificateNumber"],
                "address": address,
                "band": row.get("currentEnergyEfficiencyBand"),
                "date": (row.get("registrationDate") or "")[:10],
            }
            key = str(row.get("uprn") or address.lower())
            if key not in newest or found["date"] > newest[key]["date"]:
                newest[key] = found
        return sorted(newest.values(), key=_by_number)

    async def home(self, number: str) -> Home | None:
        data = await self._get("/api/certificate", {"certificate_number": number})
        return to_home(data) if isinstance(data, dict) else None


def _by_number(row: dict) -> tuple:
    """Sorts 2 before 10."""
    number = re.search(r"\d+", row["address"])
    return (int(number.group()) if number else 0, row["address"])


def _descriptions(data: dict, field: str) -> list[str]:
    """Older schemas give a plain string and newer ones {"value": ...}."""
    items = data.get(field) or []
    out = []
    for item in items if isinstance(items, list) else [items]:
        text = item.get("description") if isinstance(item, dict) else None
        if isinstance(text, dict):
            text = text.get("value")
        if isinstance(text, str):
            out.append(text.lower())
    return out


def to_home(data: dict) -> Home:
    """Turns certificate JSON into a Home. Raises LookupFailed if the basics are missing."""
    band, area = data.get("current_energy_efficiency_band"), data.get("total_floor_area")
    if isinstance(area, dict):
        area = area.get("value")
    text = " ".join(_descriptions(data, "main_heating"))
    heating = ("heat_pump" if "heat pump" in text else "gas" if "mains gas" in text
               else "electric" if "electric" in text else None)
    if not (band and area and heating):
        raise LookupFailed("This certificate has no rating, floor area or heating type that we can "
                           "price (gas or electric). You can enter your details instead.")

    heat = data.get("renewable_heat_incentive") or {}
    savings = {key: abs(float(heat[field]))
               for key, field in (("insulation", "impact_of_loft_insulation"),
                                  ("cladding", "impact_of_solid_wall_insulation")) if heat.get(field)}
    done = {}
    kind = str(data.get("dwelling_type") or "").lower()
    walls, roofs = _descriptions(data, "walls"), _descriptions(data, "roofs")
    if "flat" in kind or "maisonette" in kind:
        savings = {}
        for key in ("insulation", "cladding", "solar", "loft_conversion"):
            done[key] = "Needs the whole building to agree"
    else:
        if "cladding" not in savings and walls and not any("solid" in w and "no insulation" in w for w in walls):
            done["cladding"] = "No uninsulated solid walls on the certificate"
        depth = re.search(r"(\d+)\s*mm", roofs[0]) if roofs else None
        if "insulation" not in savings and depth and int(depth[1]) >= 250:
            done["insulation"] = f"Already {depth[1]} mm"
    if data.get("multiple_glazed_proportion") == 100:
        done["windows"] = "Already double glazed"
    if heating == "heat_pump":
        done["heat_pump"] = "Already fitted"

    address = ", ".join(str(data[k]) for k in ("address_line_1", "post_town", "postcode") if data.get(k))
    return Home(
        label=address or "Your home", origin="certificate", band=band,
        score=data.get("energy_rating_current"), floor_area=area, heating=heating,
        space_heat=heat.get("space_heating_existing_dwelling"), water_heat=heat.get("water_heating"),
        heat_savings=savings, already_done=done, certificate_date=data.get("registration_date"),
        looks_like=next((name for word, name in LOOKS if word in kind), None),
    )
