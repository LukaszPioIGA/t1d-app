import os
import secrets
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

from app import db
from app.models import Entry, Glucose, Insulin, Meal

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


# The default handler echoes the input back: NaN then crashes the response with a 500.
@app.exception_handler(RequestValidationError)
def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


def save(table: str, entry: Entry) -> dict:
    return db.insert(table, entry.model_dump() | {"taken_at": entry.taken_at.isoformat()})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@api.post("/glucose", status_code=201)
def add_glucose(entry: Glucose) -> dict:
    return save("glucose", entry)


@api.get("/glucose")
def list_glucose(limit: Limit = 100) -> list[dict]:
    return db.latest("glucose", limit)


@api.post("/insulin", status_code=201)
def add_insulin(entry: Insulin) -> dict:
    return save("insulin", entry)


@api.get("/insulin")
def list_insulin(limit: Limit = 100) -> list[dict]:
    return db.latest("insulin", limit)


@api.post("/meals", status_code=201)
def add_meal(entry: Meal) -> dict:
    return save("meals", entry)


@api.get("/meals")
def list_meals(limit: Limit = 100) -> list[dict]:
    return db.latest("meals", limit)


app.include_router(api)
