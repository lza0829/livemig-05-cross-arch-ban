"""异架开迁红灯：跨宿架构不一致必须禁止开迁。

覆盖：
- 开迁回红灯，拒迁证含源架、目标架、拒迁证号；
- 拒证缺失时预拷流水不得出现首轮行；
- 迁程眉跨架徽灭、迁成核架构位拒；
- 客机档、预拷流水、迁程眉、页差帘、迁成核五处都能指到架别。
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("数据目录", str(ROOT / "data-smoke"))
os.environ.setdefault("预置目录", str(ROOT / "fixtures"))

from app.main import app  # noqa: E402
from app.seed import 初始化库  # noqa: E402


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    初始化库()
    yield


def _开():
    c = TestClient(app)
    c.post("/api/纳入客机")
    return c


def test_异架开迁红灯():
    c = _开()
    r = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"})
    body = r.json()
    assert body["ok"] is False, body
    assert body["码"] == "跨架禁迁"
    assert body["源架"] == "x86_64"
    assert body["目标架"] == "aarch64"
    assert body["拒迁证号"].startswith("跨架拒证-")


def test_拒证含三要素():
    c = _开()
    body = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"}).json()
    证 = body["拒迁证"]
    assert 证["源架"] == "x86_64"
    assert 证["目标架"] == "aarch64"
    assert 证["证号"] == body["拒迁证号"]
    got = c.get(f"/api/拒迁证/{body['拒迁证号']}").json()
    assert got["ok"] is True
    assert got["证"]["源架"] and got["证"]["目标架"]


def test_拒证缺失不落首轮():
    c = _开()
    c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"})
    总 = c.get("/api/总览").json()
    assert 总["预拷"] == []
    assert 总["迁程"] == []
    assert len(总["拒迁证"]) >= 1


def test_五处可指到():
    c = _开()
    c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"})
    总 = c.get("/api/总览").json()
    # 客机档有架列；宿机表有源/目标架
    客 = 总["客机"][0]
    assert 客["架列"]
    assert {r["宿号"]: r["架别"] for r in 总["宿机表"]}["宿甲"] == "x86_64"
    # 迁成核架构位非空，且跨架徽亮
    核 = 总["迁成核"]
    assert 核["架构位"]["源架"] == "x86_64"
    assert 核["架构位"]["目标架"] == "aarch64"
    assert 核["架构位"]["跨架"] is True
    assert 核["通过"] is False


def test_异架错码仍禁迁():
    """错码/前缀跨架也不得绕闸：改宿机表架别成前缀仍需拒。"""
    c = _开()
    c.post("/api/置宿架", json={"宿号": "宿乙", "架别": "x86_64-aarch64"})
    body = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"}).json()
    assert body["ok"] is False
    assert body["码"] == "跨架禁迁"
    assert body["拒迁证号"].startswith("跨架拒证-")


def test_邻宿同架不改本迁拒证():
    """宿丙与源架同别，不影响宿乙这笔的拒证。"""
    c = _开()
    a = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"}).json()
    证前 = a["拒迁证号"]
    b = c.post("/api/架别对", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿丙"}).json()
    assert b["拒迁证号"] is None  # 邻宿同架可开，无拒证
    got = c.get(f"/api/拒迁证/{证前}").json()
    assert got["证"]["目标架"] == "aarch64"


def test_三列顺序():
    c = _开()
    c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"})
    r = c.post("/api/架别对", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"}).json()
    assert r["三列"] == [r["拒迁证号"], "aarch64", "x86_64"]


def test_页差帘异架估徽必反应():
    """页差帘按异架估时，迁程眉跨架徽必须有反应。"""
    c = _开()
    # 伪造异架半写迁程并写页差帘，绕过闸——审计必须抓到徽未反应。
    from app.db import connect
    con = connect()
    con.execute(
        "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态,源架,目标架,跨架徽,预拷轮次) "
        "VALUES ('伪程-帘','机甲','宿甲','宿乙',1,'成','x86_64','aarch64',NULL,1)"
    )
    con.execute(
        "INSERT INTO 页差帘(帘号,程号,源页账,对端页账,差数,源架,目标架,跨架,估架,字节估) "
        "VALUES ('伪帘-1','伪程-帘',4096,4000,96,'x86_64','aarch64',1,'aarch64',67108864)"
    )
    con.commit()
    con.close()
    审计 = c.get("/api/审计").json()
    assert 审计["通过"] is False
    assert any(x["类"] == "页差帘异架估但跨架徽未反应" for x in 审计["错项"])
