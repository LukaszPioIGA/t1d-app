"""All values here are synthetic."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

KEY = {"X-API-Key": "test-key"}
T = "2030-01-01T12:00:00+01:00"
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
    assert created.json()["taken_at"] == "2030-01-01T11:00:00+00:00"
    assert client.get(path, headers=KEY).json() == [created.json()]


def test_list_is_newest_first_across_time_zones(client):
    for taken_at, value in [("2030-01-01T12:00:00+01:00", 100), ("2030-01-01T11:30:00+00:00", 200)]:
        client.post("/glucose", json={"taken_at": taken_at, "mg_dl": value}, headers=KEY)
    rows = client.get("/glucose?limit=1", headers=KEY).json()
    assert [r["mg_dl"] for r in rows] == [200]


@pytest.mark.parametrize(
    "path, change",
    [
        ("/glucose", {"taken_at": "2030-01-01T12:00:00"}),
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
