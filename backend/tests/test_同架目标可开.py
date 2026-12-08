"""同架目标可开：源架与目标架一致时开迁为绿，整条链可跑通。"""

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


def test_同架目标可开():
    c = TestClient(app)
    c.post("/api/纳入客机")
    r = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿丙"}).json()
    assert r["ok"] is True, r
    assert r["源架"] == "x86_64" and r["目标架"] == "x86_64"
    assert r["跨架徽"] == "同架"
    总 = c.get("/api/总览").json()
    assert 总["预拷"] and 总["预拷"][0]["程号"] == r["程号"]
    assert 总["迁程"][0]["跨架徽"] == "同架"
    assert 总["迁成核"]["架构位"]["一致"] is True
    assert 总["审计"]["通过"] is True


def test_同架主链迁成核():
    c = TestClient(app)
    r = c.post("/api/零一主链").json()
    assert r["ok"] is True, r
    assert r["迁成核"]["通过"] is True
    assert r["迁成核"]["架构位"]["一致"] is True
    assert r["迁成核"]["架构位"]["跨架徽"] == "同架"
    assert c.get("/api/审计").json()["通过"] is True


def test_同架页差帘按目标架估():
    c = TestClient(app)
    c.post("/api/纳入客机")
    r = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿丙"}).json()
    b = c.post("/api/追赶一轮", json={"程号": r["程号"]}).json()
    while b.get("ok") and b.get("收敛") != "是":
        b = c.post("/api/追赶一轮", json={"程号": r["程号"]}).json()
    c.post("/api/开窗切轨", json={"程号": r["程号"]})
    d = c.post("/api/对端认领起卷", json={"程号": r["程号"]}).json()
    assert d["ok"] is True
    assert d["页差"]["跨架"] is False
    assert d["页差"]["估架"] == "x86_64"
    # 4096 页 × 4096 字节
    assert d["页差"]["字节估"] == 4096 * 4096
