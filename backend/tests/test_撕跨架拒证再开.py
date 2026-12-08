"""撕跨架拒证再开：撕掉拒迁证后再开异架仍为红，且会补一张新证。"""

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


def _开异(c):
    return c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"}).json()


def test_撕跨架拒证再开为红():
    c = TestClient(app)
    c.post("/api/纳入客机")
    a = _开异(c)
    assert a["ok"] is False and a["拒迁证号"]
    assert c.post("/api/撕拒迁证", json={"证号": a["拒迁证号"]}).json()["ok"] is True
    assert c.get(f"/api/拒迁证/{a['拒迁证号']}").json()["ok"] is False
    b = _开异(c)
    assert b["ok"] is False
    assert b["码"] == "跨架禁迁"
    assert b["拒迁证号"] != a["拒迁证号"]
    # 新证仍在
    assert c.get(f"/api/拒迁证/{b['拒迁证号']}").json()["ok"] is True


def test_无证却开出程整笔错():
    """人工伪造一条无证的跨架迁程：审计应整笔错。"""
    c = TestClient(app)
    c.post("/api/纳入客机")
    r = c.post("/api/造半写", json={"机号": "机甲"}).json()
    c.post("/api/清半写", json={})
    # 造半写留下的是半写行；清掉后不应有残留。再造一条干净的伪造迁程：
    from app.db import connect
    con = connect()
    con.execute(
        "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态,源架,目标架,跨架徽,预拷轮次) "
        "VALUES ('伪造001','机甲','宿甲','宿乙',1,'预拷','x86_64','aarch64','跨架',1)"
    )
    con.execute(
        "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估,源架,目标架,半写) "
        "VALUES ('伪流001','伪造001',1,4096,4096,'x86_64','aarch64',0)"
    )
    con.commit()
    con.close()
    审计 = c.get("/api/审计").json()
    assert 审计["通过"] is False
    assert any(x["类"] == "无证开程" for x in 审计["错项"])
    assert any(x["类"] == "跨架首轮残留" for x in 审计["错项"])
    核 = c.get("/api/迁成核").json()
    assert 核["通过"] is False
