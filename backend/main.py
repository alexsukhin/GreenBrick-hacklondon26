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
from greenbrick.samples import DETAILS, SAMPLES

load_dotenv()
log = logging.getLogger("greenbrick")
POSTCODE = re.compile(r"([A-Z]{1,2}\d[A-Z\d]?) ?(\d[A-Z]{2})")


@asynccontextmanager
async def lifespan(app: FastAPI):
    token = os.getenv("EPC_API_TOKEN")
    key, url = os.getenv("IBEX_API_KEY"), os.getenv("IBEX_BASE_URL")
    app.state.certificates = CertificateClient(token) if token else None
    app.state.planning = area.PlanningClient(key, url) if key and url else None
    yield
    if app.state.certificates:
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


def certificates() -> CertificateClient:
    if not app.state.certificates:
        raise HTTPException(503, "Certificate lookup is not set up here. You can enter your details instead.")
    return app.state.certificates


@app.get("/api/start")
def start() -> dict:
    return {
        "certificate_lookup": app.state.certificates is not None,
        "samples": [{"key": k, "detail": DETAILS[k], "home": h} for k, h in SAMPLES.items()],
    }


@app.post("/api/report")
def report(request: ReportRequest) -> dict:
    return model.report(request.home, request.budget, request.goal, request.chosen, date.today())


@app.get("/api/certificates")
async def find_certificates(postcode: str) -> list[dict]:
    postcode = clean_postcode(postcode)
    try:
        return await certificates().search(postcode)
    except LookupFailed as error:
        raise HTTPException(502, str(error)) from error


@app.get("/api/certificates/{number}")
async def certificate(number: str) -> Home:
    if not re.fullmatch(r"\d{4}(-\d{4}){4}", number):
        raise HTTPException(422, "That is not a certificate number.")
    try:
        home = await certificates().home(number)
    except LookupFailed as error:
        raise HTTPException(502, str(error)) from error
    if not home:
        raise HTTPException(404, "No certificate has that number.")
    return home


@app.get("/api/area")
async def around(postcode: str) -> dict:
    return await area.describe(clean_postcode(postcode), app.state.planning)


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True), name="frontend")
