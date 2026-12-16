"""GreenBrick: which home energy upgrades pay back."""

import logging
import os
import re
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from greenbrick import area, model
from greenbrick.assumptions import UPGRADES
from greenbrick.certificates import CertificateClient, LookupFailed
from greenbrick.home import Home
from greenbrick.samples import DETAILS, SAMPLE_POSTCODE, SAMPLES, NotSetUp, SampleCertificates, SamplePlanning

load_dotenv()
log = logging.getLogger("greenbrick")
POSTCODE = re.compile(r"([A-Z]{1,2}\d[A-Z\d]?) ?(\d[A-Z]{2})")


@asynccontextmanager
async def lifespan(app: FastAPI):
    token = os.getenv("EPC_API_TOKEN")
    key, url = os.getenv("IBEX_API_KEY"), os.getenv("IBEX_BASE_URL")
    app.state.certificates = CertificateClient(token) if token else SampleCertificates()
    app.state.planning = area.PlanningClient(key, url) if key and url else None
    yield
    await app.state.certificates.close()


app = FastAPI(title="GreenBrick", lifespan=lifespan)

# This app serves its own page, so no other site needs access by default.
origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.exception_handler(Exception)
async def unexpected(request: Request, error: Exception) -> JSONResponse:
    log.error("unhandled error on %s", request.url.path, exc_info=error)
    return JSONResponse({"detail": "Something went wrong on our side."}, status_code=500)


class ReportRequest(BaseModel):
    home: Home
    budget: float = Field(ge=0, le=1_000_000)
    goal: Literal["money", "carbon", "band_c"] = "money"
    chosen: list[str] | None = Field(default=None, max_length=len(UPGRADES))


def clean_postcode(text: str) -> str:
    match = POSTCODE.fullmatch(" ".join(text.upper().split()))
    if not match:
        raise HTTPException(422, "Enter a full UK postcode.")
    return f"{match[1]} {match[2]}"


@app.get("/api/start")
def start() -> dict:
    return {
        "planning_on": app.state.planning is not None,
        # Set only when there is no token, so made-up homes never sit beside real ones.
        "sample_postcode": SAMPLE_POSTCODE if app.state.certificates.sample else None,
        "samples": [{"key": k, "detail": DETAILS[k], "home": h} for k, h in SAMPLES.items()],
    }


@app.post("/api/report")
def report(request: ReportRequest) -> dict:
    return model.report(request.home, request.budget, request.goal, request.chosen, date.today())


@app.get("/api/certificates")
async def find_certificates(postcode: str) -> dict:
    client = app.state.certificates
    try:
        return {"sample": client.sample, "homes": await client.search(clean_postcode(postcode))}
    except NotSetUp as error:
        raise HTTPException(503, "Looking up real certificates is not set up here. "
                                 "You can enter your details below instead.") from error
    except LookupFailed as error:
        raise HTTPException(502, str(error)) from error


@app.get("/api/certificates/{number}")
async def certificate(number: str) -> Home:
    if not re.fullmatch(r"\d{4}(-\d{4}){4}", number):
        raise HTTPException(422, "That is not a certificate number.")
    try:
        home = await app.state.certificates.home(number)
    except LookupFailed as error:
        raise HTTPException(502, str(error)) from error
    if not home:
        raise HTTPException(404, "No certificate has that number.")
    return home


@app.get("/api/area")
async def around(postcode: str) -> dict:
    postcode = clean_postcode(postcode)
    if postcode == SAMPLE_POSTCODE:
        raise HTTPException(422, "That is our sample postcode, so there is nothing to look up. Try a real one.")
    return await area.describe(postcode, app.state.planning)


@app.get("/api/examples/{key}/planning")
async def example_planning(key: str) -> dict:
    """Made-up applications, and only for the example homes."""
    if key not in SAMPLES:
        raise HTTPException(404, "There is no example home with that name.")
    planning = SamplePlanning()
    found = await planning.nearby(None, {"example": key})
    return {"sample": planning.sample, "applications": found, "upgrades": area.evidence(found),
            **planning.streets(key)}


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True), name="frontend")
