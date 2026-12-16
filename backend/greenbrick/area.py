"""Facts about a postcode from open services that need no key, plus optional planning data.

Each lookup returns None when it fails, so the page can say "could not check"
instead of implying an answer.
"""

import asyncio
import logging
import re
import statistics
from datetime import date, timedelta

import httpx

log = logging.getLogger(__name__)
FAILURES = (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError)


async def locate(client: httpx.AsyncClient, postcode: str) -> dict | None:
    try:
        response = await client.get(f"https://api.postcodes.io/postcodes/{postcode.replace(' ', '')}")
        result = response.raise_for_status().json()["result"]
        return {"latitude": result["latitude"], "longitude": result["longitude"],
                "country": result.get("country")}
    except FAILURES:
        log.warning("postcode lookup failed")
        return None


def outline(shape: str) -> list[list[list[float]]]:
    """The rings of a POLYGON or MULTIPOLYGON, each a list of [longitude, latitude]."""
    return [[[round(float(n), 5) for n in pair.split()] for pair in ring.split(",")]
            for ring in re.findall(r"\(([^()]+)\)", shape)]


async def conservation_area(client: httpx.AsyncClient, place: dict) -> dict | None:
    try:
        response = await client.get("https://www.planning.data.gov.uk/entity.json", params={
            "dataset": "conservation-area", "latitude": place["latitude"],
            "longitude": place["longitude"], "limit": 1})
        found = response.raise_for_status().json()["entities"]
        if not found:
            return {"inside": False, "name": None, "outline": []}
        return {"inside": True, "name": found[0].get("name"), "outline": outline(found[0].get("geometry") or "")}
    except FAILURES:
        log.warning("conservation area lookup failed")
        return None


async def recent_sales(client: httpx.AsyncClient, postcode: str) -> dict | None:
    """The last ten sales in one postcode. `postcode` must already be validated."""
    query = f"""
    PREFIX ppi: <http://landregistry.data.gov.uk/def/ppi/>
    PREFIX common: <http://landregistry.data.gov.uk/def/common/>
    SELECT ?amount ?date WHERE {{
      ?sale ppi:pricePaid ?amount ; ppi:transactionDate ?date ; ppi:propertyAddress ?address .
      ?address common:postcode "{postcode}" .
    }} ORDER BY DESC(?date) LIMIT 10"""
    try:
        response = await client.post("https://landregistry.data.gov.uk/landregistry/query",
                                     data={"query": query},
                                     headers={"Accept": "application/sparql-results+json"})
        rows = response.raise_for_status().json()["results"]["bindings"]
        if not rows:
            return {"count": 0}
        return {"count": len(rows), "median": statistics.median(float(r["amount"]["value"]) for r in rows),
                "oldest": rows[-1]["date"]["value"][:4], "newest": rows[0]["date"]["value"][:4]}
    except FAILURES:
        log.warning("price paid lookup failed")
        return None


UPGRADE_WORDS = {key: re.compile(words, re.I) for key, words in {
    "insulation": r"\b(loft|roof) insulation\b",
    "cladding": r"\bcladding\b|\b(outside|external|solid) wall insulation\b",
    "windows": r"(?<!dormer )\bwindows?\b|\bglazing\b",
    "heat_pump": r"\b(heat pumps?|ashp|gshp)\b",
    "solar": r"\b(solar|photovoltaics?|pv)\b",
    "battery": r"\bbattery\b",
    "loft_conversion": r"\bloft conversion\b|\bdormers?\b",
    "ev_charger": r"\b(ev|car|electric vehicle) charg\w+",
}.items()}


def decision_days(row: dict) -> int | None:
    try:
        return (date.fromisoformat(row["decided_date"][:10]) - date.fromisoformat(row["application_date"][:10])).days
    except (KeyError, TypeError, ValueError):
        return None


def related(rows: list[dict]) -> list[dict]:
    """The approved applications that mention one of our upgrades."""
    found = []
    for row in rows:
        proposal = row.get("proposal") or ""
        upgrades = [key for key, words in UPGRADE_WORDS.items() if words.search(proposal)]
        if upgrades and row.get("normalised_decision", "Approved") == "Approved":
            found.append({"reference": row.get("planning_reference"), "proposal": proposal[:200],
                          "upgrades": upgrades, "decided": row.get("decided_date"), "days": decision_days(row),
                          "rating": row.get("current_energy_rating"), "address": row.get("address"),
                          "plot": row.get("plot")})
    return found


def evidence(applications: list[dict]) -> dict[str, dict]:
    """What approved applications say about each upgrade. None found is not a refusal, so it gets no score."""
    out = {}
    for key in UPGRADE_WORDS:
        same = [a for a in applications if key in a["upgrades"]]
        days = [a["days"] for a in same if a["days"] is not None]
        out[key] = {"approved": len(same), "average_days": round(statistics.mean(days)) if days else None,
                    "feasibility": "High" if len(same) >= 3 else "Medium" if same else None}
    return out


GUIDE = ("https://www.gov.uk/government/publications/permitted-development-rights-for-householders-technical-guidance/"
         "permitted-development-rights-for-householders-technical-guidance")
PORTAL = "https://www.planningportal.co.uk/permission/common-projects/"

# What changes in a conservation area in England. The other upgrades have no special rule we could find.
CONSERVATION_RULES = {
    "cladding": ("Cladding or rendering the outside needs planning permission.", GUIDE),
    "windows": ("There may be extra limits on new windows, so ask the council first.",
                PORTAL + "doors-and-windows/planning-permission/"),
    "heat_pump": ("Without permission, it cannot go on a wall or roof facing a road, or nearer the road than the house.",
                  PORTAL + "heat-pumps/planning-permission-air-source-heat-pump/"),
    "solar": ("Without permission, panels cannot go on a wall facing a road.",
              PORTAL + "solar-panels/planning-permission-solar-equipment-mounted-on-a-house-or-a-block-of-flats-or-on-a-building"),
    "loft_conversion": ("Extending the roof, for example with a dormer, needs planning permission.", GUIDE),
}


class PlanningClient:
    """Optional: approved planning applications nearby, from an IBex-compatible API.

    Off unless IBEX_API_KEY and IBEX_BASE_URL are both set. There is no default
    address on purpose: you need the provider's permission to use it.
    """

    sample = False

    def __init__(self, api_key: str, base_url: str):
        self._key, self._url = api_key, base_url.rstrip("/")

    async def nearby(self, client: httpx.AsyncClient, place: dict) -> list[dict] | None:
        today = date.today()
        body = {
            "input": {"srid": 4326, "coordinates": [place["longitude"], place["latitude"]],
                      "radius": 500, "page": 1, "page_size": 200, "date_range_type": "validated",
                      "date_from": (today - timedelta(days=3 * 365)).isoformat(),
                      "date_to": today.isoformat()},
            "filters": {"normalised_decision": ["Approved"]},
        }
        try:
            response = await client.post(f"{self._url}/search", json=body,
                                         headers={"Authorization": f"Bearer {self._key}"})
            return related(response.raise_for_status().json())
        except FAILURES:
            log.warning("planning lookup failed")
            return None


async def describe(postcode: str, planning: PlanningClient | None = None,
                   transport: httpx.AsyncBaseTransport | None = None) -> dict:
    async with httpx.AsyncClient(timeout=8, transport=transport, follow_redirects=True) as client:
        place, sales = await asyncio.gather(locate(client, postcode), recent_sales(client, postcode))

        async def skip():
            return None

        # The conservation area data covers England only, so elsewhere "none" would be wrong.
        covered = place and place["country"] == "England"
        conservation, nearby = await asyncio.gather(
            conservation_area(client, place) if covered else skip(),
            planning.nearby(client, place) if place and planning else skip())
    inside = conservation and conservation["inside"]
    return {"postcode": postcode, "place": place, "sales": sales, "conservation_area": conservation,
            "rules": [{"key": k, "text": text, "url": url} for k, (text, url) in CONSERVATION_RULES.items()]
            if inside else [],
            "planning": nearby, "planning_on": planning is not None}
