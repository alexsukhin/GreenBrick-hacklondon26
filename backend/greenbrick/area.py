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
        return {"latitude": result["latitude"], "longitude": result["longitude"]}
    except FAILURES:
        log.warning("postcode lookup failed")
        return None


async def conservation_area(client: httpx.AsyncClient, place: dict) -> dict | None:
    try:
        response = await client.get("https://www.planning.data.gov.uk/entity.json", params={
            "dataset": "conservation-area", "latitude": place["latitude"],
            "longitude": place["longitude"], "limit": 1})
        found = response.raise_for_status().json()["entities"]
        return {"inside": bool(found), "name": found[0].get("name") if found else None}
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


UPGRADE_WORDS = re.compile(
    r"\b(insulation|cladding|windows?|glazing|heat pumps?|ashp|gshp|solar|photovoltaics?|pv|"
    r"loft conversion|dormer|battery storage|ev charg\w+)\b", re.I)


def related(rows: list[dict]) -> list[dict]:
    """The first few applications that mention one of our upgrades."""
    return [{"reference": r.get("planning_reference"), "proposal": r["proposal"][:200]}
            for r in rows if UPGRADE_WORDS.search(r.get("proposal") or "")][:6]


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

        conservation, nearby = await asyncio.gather(
            conservation_area(client, place) if place else skip(),
            planning.nearby(client, place) if place and planning else skip())
    return {"postcode": postcode, "sales": sales, "conservation_area": conservation,
            "planning": nearby, "planning_on": planning is not None}
