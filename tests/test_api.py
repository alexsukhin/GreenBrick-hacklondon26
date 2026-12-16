import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

import main
from greenbrick import area
from greenbrick.certificates import CertificateClient, LookupFailed, to_home

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def client_for(handler):
    return CertificateClient("test-token", transport=httpx.MockTransport(handler))


@pytest.fixture
def web(monkeypatch):
    for name in ("EPC_API_TOKEN", "IBEX_API_KEY", "IBEX_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    with TestClient(main.app, raise_server_exceptions=False) as client:
        yield client


def test_search_keeps_the_newest_certificate_per_address():
    def handler(request):
        assert request.headers["authorization"] == "Bearer test-token"
        assert request.url.path == "/api/domestic/search"
        assert request.url.params["postcode"] == "A0 0AA"
        return httpx.Response(200, json=fixture("search.json"))

    rows = asyncio.run(client_for(handler).search("A0 0AA"))
    assert [(r["address"], r["band"]) for r in rows] == [("2 Example Street", "D"), ("10 Example Street", "C")]


def test_no_certificates_is_an_empty_list():
    assert asyncio.run(client_for(lambda r: httpx.Response(404, json={})).search("A0 0AA")) == []


@pytest.mark.parametrize("response", [httpx.Response(500), httpx.Response(429), httpx.Response(200, text="<html>")])
def test_failure_is_reported_not_replaced_with_a_made_up_home(response):
    with pytest.raises(LookupFailed):
        asyncio.run(client_for(lambda r: response).home("1111-2222-3333-4444-5555"))


def test_certificate_becomes_a_home():
    home = to_home(fixture("certificate.json")["data"])
    assert (home.band, home.score, home.floor_area, home.heating) == ("E", 50, 55, "gas")
    assert home.space_heat == 13120 and home.heat_savings == {"insulation": 2114, "cladding": 3560}
    assert home.already_done == {"windows": "Already double glazed"}


def test_older_certificates_use_plain_text():
    data = fixture("certificate.json")["data"]
    data["main_heating"] = [{"description": "Air source heat pump, radiators, electric"}]
    assert to_home(data).heating == "heat_pump"


def test_certificate_without_the_basics_is_refused():
    data = fixture("certificate.json")["data"]
    del data["total_floor_area"]
    with pytest.raises(LookupFailed):
        to_home(data)


def test_works_with_no_keys(web):
    start = web.get("/api/start").json()
    assert start["certificate_lookup"] is False
    for sample in start["samples"]:
        assert web.post("/api/report", json={"home": sample["home"], "budget": 10_000}).status_code == 200
    assert web.get("/api/certificates", params={"postcode": "A0 0AA"}).status_code == 503
    assert main.app.state.planning is None


def test_bad_input_is_refused(web):
    assert web.get("/api/area", params={"postcode": 'A0 0AA" } #'}).status_code == 422
    home = {"band": "H", "floor_area": 80, "heating": "gas"}
    assert web.post("/api/report", json={"home": home, "budget": 1}).status_code == 422


def test_errors_do_not_leak(web, monkeypatch):
    def broken(*args):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(main.model, "report", broken)
    home = {"band": "D", "floor_area": 80, "heating": "gas"}
    response = web.post("/api/report", json={"home": home, "budget": 1})
    assert response.status_code == 500 and "secret" not in response.text


def test_failed_area_lookups_are_unknown():
    out = asyncio.run(area.describe("A0 0AA", transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    assert out["sales"] is None and out["conservation_area"] is None
