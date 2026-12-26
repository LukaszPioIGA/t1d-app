"""All values here are synthetic."""

import pytest

from app import db


@pytest.mark.parametrize("table", ["sqlite_master", "glucose; DROP TABLE glucose", "", "Glucose"])
def test_unknown_table_is_rejected(tmp_path, monkeypatch, table):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.init()
    with pytest.raises(ValueError):
        db.insert(table, {"taken_at": "2020-01-01T00:00:00+00:00", "mg_dl": 100})
    with pytest.raises(ValueError):
        db.latest(table, 10)
