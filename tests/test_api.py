"""All values here are synthetic."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import LOCAL

KEY = {"X-API-Key": "test-key"}
T = "2020-01-01T12:00:00+01:00"
VALID = {
    "/glucose": {"taken_at": T, "mg_dl": 120},
    "/insulin": {"taken_at": T, "units": 4.5, "kind": "bolus"},
    "/meals": {"taken_at": T, "description": "test meal", "carbs_g": 40},
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("API_KEY", "test-key")
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("path", VALID)
def test_save_and_list(client, path):
    created = client.post(path, json=VALID[path], headers=KEY)
    assert created.status_code == 201
    assert created.json()["taken_at"] == "2020-01-01T12:00:00+01:00"
    assert client.get(path, headers=KEY).json() == [created.json()]


def test_shown_in_warsaw_time_with_offset(client):
    _glucose_at(client, "2020-01-01T11:00:00+00:00", 110)  # winter
    _glucose_at(client, "2020-07-01T10:00:00+00:00", 120)  # summer
    rows = client.get("/glucose", headers=KEY).json()
    assert [r["taken_at"] for r in rows] == ["2020-07-01T12:00:00+02:00", "2020-01-01T12:00:00+01:00"]


def test_list_is_newest_first_across_time_zones(client):
    for taken_at, value in [("2020-01-01T12:00:00+01:00", 100), ("2020-01-01T11:30:00+00:00", 200)]:
        client.post("/glucose", json={"taken_at": taken_at, "mg_dl": value}, headers=KEY)
    rows = client.get("/glucose?limit=1", headers=KEY).json()
    assert [r["mg_dl"] for r in rows] == [200]


@pytest.mark.parametrize(
    "path, change",
    [
        ("/glucose", {"taken_at": "2020-03-29T02:30:00"}),  # skipped by the DST change in Warsaw
        ("/glucose", {"taken_at": "0001-01-01T00:00:00+01:00"}),
        ("/glucose", {"taken_at": "9999-12-31T23:59:59-01:00"}),
        ("/glucose", {"mg_dl": 1001}),
        ("/glucose", {"mg_dl": "120"}),
        ("/insulin", {"units": True}),
        ("/insulin", {"units": "4.5"}),
        ("/insulin", {"name": "x" * 101}),
        ("/insulin", {"name": "   "}),
        ("/insulin", {"name": ""}),
        ("/meals", {"carbs_g": True}),
        ("/meals", {"carbs_g": 501}),
        ("/meals", {"description": "x" * 501}),
        ("/glucose", {"mg_dl": 5}),
        ("/insulin", {"units": 0}),
        ("/insulin", {"units": 101}),
        ("/insulin", {"kind": "other"}),
        ("/insulin", {"nmae": "typo"}),
        ("/meals", {"carbs_g": -1}),
        ("/meals", {"description": "   "}),
    ],
)
def test_invalid_input_is_not_saved(client, path, change):
    assert client.post(path, json=VALID[path] | change, headers=KEY).status_code == 422
    assert client.get(path, headers=KEY).json() == []


@pytest.mark.parametrize(
    "path, field", [(p, f) for p, body in VALID.items() for f in body]
)
def test_required_fields(client, path, field):
    body = {k: v for k, v in VALID[path].items() if k != field}
    assert client.post(path, json=body, headers=KEY).status_code == 422
    assert client.get(path, headers=KEY).json() == []


@pytest.mark.parametrize(
    "path, change",
    [
        ("/glucose", {"mg_dl": 10}),
        ("/glucose", {"mg_dl": 1000}),
        ("/insulin", {"units": 100}),
        ("/meals", {"carbs_g": 0}),
        ("/meals", {"carbs_g": 500}),
    ],
)
def test_boundary_values_are_saved(client, path, change):
    assert client.post(path, json=VALID[path] | change, headers=KEY).status_code == 201


@pytest.mark.parametrize("minutes, status", [(4, 201), (6, 422)])
def test_future_time_limit(client, minutes, status):
    taken_at = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()
    body = VALID["/glucose"] | {"taken_at": taken_at}
    assert client.post("/glucose", json=body, headers=KEY).status_code == status


@pytest.mark.parametrize("minutes, status", [(4, 201), (6, 422)])
def test_future_time_limit_for_naive_time(client, minutes, status):
    # Naive means Warsaw time; the limit must still hold across the zone boundary.
    taken_at = (datetime.now(LOCAL) + timedelta(minutes=minutes)).replace(tzinfo=None).isoformat()
    body = VALID["/glucose"] | {"taken_at": taken_at}
    assert client.post("/glucose", json=body, headers=KEY).status_code == status


@pytest.mark.parametrize(
    "sent, stored",
    [
        ("2020-01-01T12:00:00+01:00", "2020-01-01T11:00:00+00:00"),
        ("2020-01-01T12:00:00", "2020-01-01T11:00:00+00:00"),  # winter: +01:00
        ("2020-07-01T12:00:00", "2020-07-01T10:00:00+00:00"),  # summer: +02:00
        ("2020-10-25T02:30:00", "2020-10-25T00:30:00+00:00"),  # repeated hour: first (summer) reading
    ],
)
def test_stored_as_utc(client, sent, stored):
    client.post("/glucose", json={"taken_at": sent, "mg_dl": 120}, headers=KEY)
    with closing(sqlite3.connect(os.environ["DB_PATH"])) as con:
        (raw,) = con.execute("SELECT taken_at FROM glucose").fetchone()
    assert raw == stored


@pytest.mark.parametrize("number", ["NaN", "Infinity"])
def test_non_finite_number_is_rejected(client, number):
    body = f'{{"taken_at": "{T}", "units": {number}, "kind": "bolus"}}'
    headers = KEY | {"Content-Type": "application/json"}
    assert client.post("/insulin", content=body, headers=headers).status_code == 422
    assert client.get("/insulin", headers=KEY).json() == []


@pytest.mark.parametrize("path", VALID)
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_key_required(client, path, headers):
    assert client.get(path, headers=headers).status_code == 401
    assert client.post(path, json=VALID[path], headers=headers).status_code == 401


def test_health_is_open(client):
    assert client.get("/health").status_code == 200


def test_refuses_to_start_without_key(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(RuntimeError), TestClient(app):
        pass


def _glucose_at(client, taken_at, value):
    assert client.post("/glucose", json={"taken_at": taken_at, "mg_dl": value}, headers=KEY).status_code == 201


@pytest.fixture
def three_readings(client):
    # Mixed offsets on purpose: the filter works on UTC instants, not on text.
    _glucose_at(client, "2020-01-01T10:00:00+00:00", 100)
    _glucose_at(client, "2020-01-01T12:00:00+01:00", 200)  # 11:00 UTC
    _glucose_at(client, "2020-01-01T13:00:00+00:00", 300)
    return client


def _values(client, query):
    return [r["mg_dl"] for r in client.get(f"/glucose?{query}", headers=KEY).json()]


def test_from_is_inclusive(three_readings):
    assert _values(three_readings, "from=2020-01-01T11:00:00Z") == [300, 200]


def test_to_is_inclusive(three_readings):
    assert _values(three_readings, "to=2020-01-01T11:00:00%2B00:00") == [200, 100]


def test_from_and_to_together(three_readings):
    assert _values(three_readings, "from=2020-01-01T10:30:00Z&to=2020-01-01T12:00:00Z") == [200]


def test_range_applies_before_limit(three_readings):
    assert _values(three_readings, "from=2020-01-01T10:30:00Z&limit=1") == [300]


def test_from_equal_to_is_allowed(three_readings):
    assert _values(three_readings, "from=2020-01-01T11:00:00Z&to=2020-01-01T11:00:00Z") == [200]


def test_range_compares_instants_not_text(client):
    _glucose_at(client, "2020-01-01T11:00:00.500000+00:00", 100)
    _glucose_at(client, "2020-01-01T11:00:00+00:00", 200)
    assert _values(client, "to=2020-01-01T11:00:00Z") == [200]
    assert _values(client, "from=2020-01-01T11:00:00Z") == [100, 200]


@pytest.mark.parametrize(
    "query",
    [
        "from=2020-01-01T13:00:00Z&to=2020-01-01T10:00:00Z",  # from after to
        "from=not-a-date",
        "from=2020-02-30",  # no such day
        "to=2020-03-29T02:30:00",  # skipped by the DST change in Warsaw
        "from=0001-01-01T00:00:00%2B01:00",  # out of range once converted to UTC
    ],
)
def test_bad_range_is_422(three_readings, query):
    assert three_readings.get(f"/glucose?{query}", headers=KEY).status_code == 422


def test_range_on_each_list(client):
    for path, body in [
        ("/insulin", {"units": 1, "kind": "basal"}),
        ("/meals", {"description": "synthetic", "carbs_g": 10}),
    ]:
        client.post(path, json=VALID[path] | {"taken_at": "2020-01-01T10:00:00Z"} | body, headers=KEY)
        assert client.get(f"{path}?from=2020-01-02T00:00:00Z", headers=KEY).json() == []
        assert len(client.get(f"{path}?from=2019-12-31T00:00:00Z", headers=KEY).json()) == 1


def test_entry_at_2330_polish_time_is_in_end_day(client):
    _glucose_at(client, "2020-01-05T23:30:00", 100)  # winter, Warsaw time
    _glucose_at(client, "2020-01-06T00:30:00", 200)
    assert _values(client, "to=2020-01-05") == [100]
    assert _values(client, "from=2020-01-05&to=2020-01-05") == [100]
    assert _values(client, "from=2020-01-06") == [200]


def test_0030_polish_time_lands_on_right_day_winter_and_summer(client):
    _glucose_at(client, "2020-01-06T00:30:00", 100)  # +01:00, i.e. 5 Jan 23:30 UTC
    _glucose_at(client, "2020-07-06T00:30:00", 200)  # +02:00, i.e. 5 Jul 22:30 UTC
    assert _values(client, "from=2020-01-06&to=2020-01-06") == [100]
    assert _values(client, "to=2020-01-05") == []
    assert _values(client, "from=2020-07-06&to=2020-07-06") == [200]
    assert _values(client, "from=2020-07-05&to=2020-07-05") == []  # the summer entry is on the 6th
    assert _values(client, "to=2020-07-05") == [100]


def test_dst_switch_day(client):
    # 2020-03-29: clocks go from 02:00 +01:00 to 03:00 +02:00 in Warsaw.
    _glucose_at(client, "2020-03-28T23:30:00", 50)  # previous day
    _glucose_at(client, "2020-03-29T01:30:00", 100)  # +01:00
    _glucose_at(client, "2020-03-29T03:30:00", 200)  # +02:00
    _glucose_at(client, "2020-03-30T00:30:00", 300)  # next day
    assert _values(client, "from=2020-03-29&to=2020-03-29") == [200, 100]
    assert _values(client, "to=2020-03-28") == [50]


def test_naive_range_bounds_are_warsaw_time(client):
    _glucose_at(client, "2020-01-01T10:00:00+00:00", 100)  # 11:00 Warsaw
    assert _values(client, "from=2020-01-01T11:00:00") == [100]
    assert _values(client, "from=2020-01-01T11:00:01") == []
    assert _values(client, "to=2020-01-01T10:59:59") == []
