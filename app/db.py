import os
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS glucose (
    id INTEGER PRIMARY KEY,
    taken_at TEXT NOT NULL,
    mg_dl INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS insulin (
    id INTEGER PRIMARY KEY,
    taken_at TEXT NOT NULL,
    units REAL NOT NULL,
    kind TEXT NOT NULL,
    name TEXT
);
CREATE TABLE IF NOT EXISTS meals (
    id INTEGER PRIMARY KEY,
    taken_at TEXT NOT NULL,
    description TEXT NOT NULL,
    carbs_g REAL NOT NULL
);
"""


def db_path() -> Path:
    return Path(os.environ.get("DB_PATH", "data/t1d.db"))


def init() -> None:
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path())) as con:
        con.executescript(SCHEMA)


# `table` and column names come only from our code, never from the request.
TABLES = frozenset({"glucose", "insulin", "meals"})


def check_table(table: str) -> None:
    if table not in TABLES:
        raise ValueError(f"unknown table: {table!r}")


def insert(table: str, row: dict) -> dict:
    check_table(table)
    columns = ", ".join(row)
    marks = ", ".join("?" * len(row))
    with closing(sqlite3.connect(db_path())) as con, con:
        cur = con.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", list(row.values()))
    return {"id": cur.lastrowid, **row}


def latest(table: str, limit: int, start: str | None = None, end: str | None = None) -> list[dict]:
    check_table(table)
    conditions, args = [], []
    if start is not None:
        conditions.append("taken_at >= ?")
        args.append(start)
    if end is not None:
        conditions.append("taken_at <= ?")
        args.append(end)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    with closing(sqlite3.connect(db_path())) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            f"SELECT * FROM {table} {where} ORDER BY taken_at DESC, id DESC LIMIT ?", (*args, limit)
        )
        return [dict(r) for r in rows]
