from __future__ import annotations

import os
from pathlib import Path

from app.db import connect, data_dir


DDL = """
CREATE TABLE IF NOT EXISTS 元(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS 客机档(
  机号 TEXT PRIMARY KEY, 名文 TEXT, 内存页估 INTEGER, 态 TEXT, 架列 TEXT
);
CREATE TABLE IF NOT EXISTS 迁程条(
  程号 TEXT PRIMARY KEY, 机号 TEXT, 源宿 TEXT, 对端宿 TEXT, 世代 INTEGER, 态 TEXT,
  源架 TEXT, 目标架 TEXT, 跨架徽 TEXT, 预拷轮次 INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS 预拷流水(
  流水号 TEXT PRIMARY KEY, 程号 TEXT, 轮次 INTEGER, 页数 INTEGER, 字节估 INTEGER,
  源架 TEXT, 目标架 TEXT, 半写 INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS 脏页环(
  环号 TEXT PRIMARY KEY, 程号 TEXT, 迭代 INTEGER, 脏页数 INTEGER, 收敛 TEXT
);
CREATE TABLE IF NOT EXISTS 切轨窗(
  窗号 TEXT PRIMARY KEY, 程号 TEXT, 停机毫秒 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 认领席(
  席号 TEXT PRIMARY KEY, 程号 TEXT, 对端卷号 TEXT, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 页差帘(
  帘号 TEXT PRIMARY KEY, 程号 TEXT, 源页账 INTEGER, 对端页账 INTEGER, 差数 INTEGER,
  源架 TEXT, 目标架 TEXT, 跨架 INTEGER DEFAULT 0, 估架 TEXT, 字节估 INTEGER
);
CREATE TABLE IF NOT EXISTS 宿机表(
  宿号 TEXT PRIMARY KEY, 架别 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 拒迁证(
  证号 TEXT PRIMARY KEY, 程号 TEXT, 机号 TEXT, 源宿 TEXT, 对端宿 TEXT,
  源架 TEXT, 目标架 TEXT, 态 TEXT, 码 TEXT
);
CREATE TABLE IF NOT EXISTS 空桩名录(名 TEXT PRIMARY KEY);
"""


def 预置目录() -> Path:
    return Path(os.environ.get("预置目录", str(Path(__file__).resolve().parents[2] / "fixtures")))


# 旧库升级：给已存在的表补列，避免旧 data 目录报错。
_补列 = {
    "客机档": [("架列", "TEXT")],
    "迁程条": [
        ("源架", "TEXT"),
        ("目标架", "TEXT"),
        ("跨架徽", "TEXT"),
        ("预拷轮次", "INTEGER DEFAULT 0"),
    ],
    "预拷流水": [("源架", "TEXT"), ("目标架", "TEXT"), ("半写", "INTEGER DEFAULT 0")],
    "页差帘": [
        ("源架", "TEXT"),
        ("目标架", "TEXT"),
        ("跨架", "INTEGER DEFAULT 0"),
        ("估架", "TEXT"),
        ("字节估", "INTEGER"),
    ],
}


def _升级旧库(con) -> None:
    for 表, 列 in _补列.items():
        try:
            现有 = {r["name"] for r in con.execute(f"PRAGMA table_info({表})").fetchall()}
        except Exception:
            continue
        for 名, 型 in 列:
            if 名 not in 现有:
                con.execute(f"ALTER TABLE {表} ADD COLUMN {名} {型}")


def 初始化库() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(DDL)
    _升级旧库(con)
    for name in [
        "预拷半截回滚", "同机幂等开迁", "双程争机互斥", "对端离线拒切", "跨宿架构禁迁",
        "迁程世代钉", "脏页顶格拒追", "追赶超时作废", "页账哈希核", "只读迁程禁改",
        "序轮空洞搁置", "忙点停机拒切", "邻机禁借页", "预拷半截收口", "维护冻迁写",
        "内存页容量钉", "封印拒开迁", "机迁卷位", "悬空对端收口", "预拷切轨热切",
        "入口宿钉闸", "同票迁核",
    ]:
        con.execute("INSERT OR IGNORE INTO 空桩名录(名) VALUES (?)", (name,))
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('迁面世代','0')")
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('拒迁证序','0')")
    # seed 把源架别和目标架别写成两套不相符的名字：宿甲 x86_64 / 宿乙 aarch64。
    # 邻宿宿丙与源架同别，仅作同架可开的目标，不改本迁的拒证。
    for 宿号, 架别 in (("宿甲", "x86_64"), ("宿乙", "aarch64"), ("宿丙", "x86_64")):
        con.execute("INSERT OR IGNORE INTO 宿机表(宿号,架别) VALUES (?,?)", (宿号, 架别))
    con.commit()
    con.close()
