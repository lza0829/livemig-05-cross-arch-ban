"""跨架拒证半截：已写首轮的异架样本，清半写后不残留、轮次归零、再开可绿。"""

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


def test_半截样本存在():
    c = TestClient(app)
    c.post("/api/纳入客机")
    r = c.post("/api/造半写", json={"机号": "机甲"}).json()
    assert r["ok"] is True
    总 = c.get("/api/总览").json()
    半 = [p for p in 总["预拷"] if p["半写"] == 1]
    assert len(半) == 1 and 半[0]["程号"] == r["程号"]
    assert Path(r["半截文件"]).exists()
    # 异架：源架 ≠ 目标架
    迁 = [t for t in 总["迁程"] if t["程号"] == r["程号"]][0]
    assert 迁["源架"] != 迁["目标架"]


def test_清半写不残留():
    c = TestClient(app)
    c.post("/api/纳入客机")
    r = c.post("/api/造半写", json={"机号": "机甲"}).json()
    q = c.post("/api/清半写", json={}).json()
    assert q["ok"] is True
    assert q["清"] and q["已归零"] is True
    assert not Path(r["半截文件"]).exists()
    总 = c.get("/api/总览").json()
    assert 总["预拷"] == []
    assert 总["迁程"] == []
    assert c.get("/api/审计").json()["通过"] is True


def test_清半写后轮次归零():
    c = TestClient(app)
    c.post("/api/纳入客机")
    c.post("/api/造半写", json={"机号": "机甲"})
    c.post("/api/清半写", json={})
    # 再走同架，预拷轮次从 1 起算（旧半轮已归零撤除）
    r = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿丙"}).json()
    assert r["ok"] is True
    总 = c.get("/api/总览").json()
    流 = [p for p in 总["预拷"] if p["程号"] == r["程号"]]
    assert len(流) == 1 and 流[0]["轮次"] == 1 and 流[0]["半写"] == 0


def test_清残与半写交错():
    """清残（迁面卸净）与清半写交错：不留下首轮字节。"""
    c = TestClient(app)
    c.post("/api/纳入客机")
    r = c.post("/api/造半写", json={"机号": "机甲"}).json()
    c.post("/api/迁面卸净")
    c.post("/api/清半写", json={})
    总 = c.get("/api/总览").json()
    assert 总["预拷"] == [] and 总["迁程"] == []
    assert not Path(r["半截文件"]).exists()
