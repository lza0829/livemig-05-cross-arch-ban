from __future__ import annotations

import os
import sqlite3
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("数据目录", "data-smoke"))


def connect() -> sqlite3.Connection:
    data_dir().mkdir(parents=True, exist_ok=True)
    # isolation_level=None：单语句自动提交；需要整段原子时显式 BEGIN IMMEDIATE。
    con = sqlite3.connect(data_dir() / "livemig.db", timeout=30, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=30000")
    return con


def rows(con: sqlite3.Connection, sql: str, args=()) -> list[dict]:
    return [dict(r) for r in con.execute(sql, args).fetchall()]
