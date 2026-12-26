import os
import secrets
from contextlib import asynccontextmanager
import re
from datetime import date, datetime, time
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import AfterValidator

from app import db
from app.models import LOCAL, Entry, Glucose, Insulin, Meal, normalize_utc

api_key_header = APIKeyHeader(name="X-API-Key")


def require_key(key: str = Depends(api_key_header)) -> None:
    if not secrets.compare_digest(key.encode(), os.environ["API_KEY"].encode()):
        raise HTTPException(401, "Invalid API key")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # No key means no start: health data must never be served unprotected.
    if not os.environ.get("API_KEY"):
        raise RuntimeError("API_KEY is not set")
    db.init()
    yield


app = FastAPI(title="t1d-app", lifespan=lifespan)
api = APIRouter(dependencies=[Depends(require_key)])
Limit = Annotated[int, Query(ge=1, le=1000)]
DATE_ONLY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _bound(v: str | None, end: bool) -> datetime | None:
    # A full time (no zone = Warsaw) or a bare date, which means that whole Warsaw day.
    if v is None:
        return None
    if DATE_ONLY.fullmatch(v):
        last = time(23, 59, 59, 999999)
        return normalize_utc(datetime.combine(date.fromisoformat(v), last if end else time.min, tzinfo=LOCAL))
    return normalize_utc(datetime.fromisoformat(v))


# Inclusive bounds on taken_at; "from" and "to" are Python keywords, hence the aliases.
Start = Annotated[str | None, AfterValidator(lambda v: _bound(v, end=False)), Query(alias="from")]
End = Annotated[str | None, AfterValidator(lambda v: _bound(v, end=True)), Query(alias="to")]


# The default handler echoes the input back: NaN then crashes the response with a 500.
@app.exception_handler(RequestValidationError)
def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


def present(row: dict) -> dict:
    # Stored as UTC; shown in Warsaw time with its offset.
    return row | {"taken_at": datetime.fromisoformat(row["taken_at"]).astimezone(LOCAL).isoformat()}


def save(table: str, entry: Entry) -> dict:
    return present(db.insert(table, entry.model_dump() | {"taken_at": entry.taken_at.isoformat()}))


def read(table: str, limit: int, start: datetime | None, end: datetime | None) -> list[dict]:
    if start and end and start > end:
        raise HTTPException(422, "from must not be later than to")
    # Same isoformat() as save(), so text comparison matches time comparison.
    lo = start.isoformat() if start else None
    hi = end.isoformat() if end else None
    return [present(r) for r in db.latest(table, limit, lo, hi)]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@api.post("/glucose", status_code=201)
def add_glucose(entry: Glucose) -> dict:
    return save("glucose", entry)


@api.get("/glucose")
def list_glucose(limit: Limit = 100, start: Start = None, end: End = None) -> list[dict]:
    return read("glucose", limit, start, end)


@api.post("/insulin", status_code=201)
def add_insulin(entry: Insulin) -> dict:
    return save("insulin", entry)


@api.get("/insulin")
def list_insulin(limit: Limit = 100, start: Start = None, end: End = None) -> list[dict]:
    return read("insulin", limit, start, end)


@api.post("/meals", status_code=201)
def add_meal(entry: Meal) -> dict:
    return save("meals", entry)


@api.get("/meals")
def list_meals(limit: Limit = 100, start: Start = None, end: End = None) -> list[dict]:
    return read("meals", limit, start, end)


app.include_router(api)
