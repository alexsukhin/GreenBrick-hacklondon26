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
    for sample in start["samples"]:
        assert web.post("/api/report", json={"home": sample["home"], "budget": 10_000}).status_code == 200
    assert main.app.state.certificates.sample and main.app.state.planning is None


def test_sample_postcode_goes_from_address_to_report(web):
    postcode = web.get("/api/start").json()["sample_postcode"]
    found = web.get("/api/certificates", params={"postcode": postcode}).json()
    assert found["sample"] is True and len(found["homes"]) == 3
    for row in found["homes"]:
        home = web.get(f"/api/certificates/{row['number']}").json()
        assert home["origin"] == "sample" and home["label"].endswith(postcode)
        assert web.post("/api/report", json={"home": home, "budget": 10_000}).status_code == 200


def test_other_postcodes_never_get_sample_homes(web):
    response = web.get("/api/certificates", params={"postcode": "SW1A 1AA"})
    assert response.status_code == 503 and "enter your details" in response.json()["detail"]


def test_examples_have_labelled_sample_planning(web):
    for sample in web.get("/api/start").json()["samples"]:
        found = web.get(f"/api/examples/{sample['key']}/planning").json()
        assert found["sample"] is True and len(found["applications"]) == 3
        assert all(a["reference"].startswith("SAMPLE/") for a in found["applications"])
    assert web.get("/api/examples/own/planning").status_code == 404


def test_real_postcodes_never_get_sample_planning():
    out = asyncio.run(area.describe("A0 0AA", transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    assert out["planning"] is None and out["planning_on"] is False


def test_sample_postcode_is_never_sent_to_real_services(web, monkeypatch):
    monkeypatch.setattr(main.area, "describe", None)
    assert web.get("/api/area", params={"postcode": "ZZ1 1ZZ"}).status_code == 422


def test_a_token_turns_the_sample_homes_off(monkeypatch):
    monkeypatch.setenv("EPC_API_TOKEN", "not-a-real-token")
    with TestClient(main.app) as client:
        assert client.get("/api/start").json()["sample_postcode"] is None
        assert main.app.state.certificates.sample is False


def test_page_labels_sample_data():
    page = Path(main.__file__).parent.parent / "frontend"
    assert 'id="address-sample" hidden>Sample data<' in (page / "index.html").read_text(encoding="utf-8")
    assert "'Sample data'" in (page / "script.js").read_text(encoding="utf-8")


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
