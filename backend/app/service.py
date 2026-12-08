from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.db import connect, data_dir, rows
from app.modules.跨宿架构禁迁 import cross_arch_gate as 闸
from app.modules.跨宿架构禁迁 import guest_arch_col, host_arch_table
from app.seed import 预置目录


# ---------------------------------------------------------------- 基础工具


def _置元(con, 键: str, 值: str) -> None:
    con.execute(
        "INSERT INTO 元(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (键, 值),
    )


def _取元(con, 键: str) -> str | None:
    r = rows(con, "SELECT 值 FROM 元 WHERE 键=?", (键,))
    return r[0]["值"] if r else None


def _序(con, 表: str, 前缀: str, 位: int = 3) -> str:
    """原子序号：元键 序-<表> 自增，删行后再开也不会撞号。"""
    n = int(_取元(con, f"序-{表}") or "0") + 1
    _置元(con, f"序-{表}", str(n))
    return f"{前缀}{n:0{位}d}"


def _next(con, prefix: str, table: str, col: str) -> str:  # 旧名兼容
    return _序(con, table, prefix)


@contextmanager
def _事务(con):
    """显式写事务：BEGIN IMMEDIATE 拿写锁，读完再写，天然序列化。"""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
    except Exception:
        try:
            con.execute("ROLLBACK")
        except sqlite3.OperationalError:
            pass
        raise
    else:
        try:
            con.execute("COMMIT")
        except sqlite3.OperationalError:
            pass


def _暂存目录() -> Path:
    d = data_dir() / "预拷暂存"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- 总览


def 总览() -> dict:
    con = connect()
    out = {
        "客机": rows(con, "SELECT * FROM 客机档 ORDER BY 机号"),
        "迁程": rows(con, "SELECT * FROM 迁程条 ORDER BY 程号"),
        "预拷": rows(con, "SELECT * FROM 预拷流水 ORDER BY 流水号"),
        "脏页": rows(con, "SELECT * FROM 脏页环 ORDER BY 环号"),
        "切轨": rows(con, "SELECT * FROM 切轨窗 ORDER BY 窗号"),
        "认领": rows(con, "SELECT * FROM 认领席 ORDER BY 席号"),
        "页差": rows(con, "SELECT * FROM 页差帘 ORDER BY 帘号"),
        "拒迁证": 闸.列证(con),
        "宿机表": host_arch_table.列宿(con),
        "客机架列": guest_arch_col.列客架(con),
        "架别对": 闸.导出架别对(con),
        "空桩": [r["名"] for r in rows(con, "SELECT 名 FROM 空桩名录 ORDER BY 名")],
        "迁成核": 迁成核(con),
        "审计": 审计(con),
    }
    con.close()
    return out


# ---------------------------------------------------------------- 架构位 / 迁成核


def _证对应(con, 程: dict) -> dict | None:
    return 闸.证符合(
        con, 程["机号"], 程["源宿"], 程["对端宿"],
        程["源架"] or "未知", 程["目标架"] or "未知",
    )


def _架位不符(con, 程: dict) -> str | None:
    """宿机表/客机架列 与 迁程存档架别 对不上 → 错。表禁优先。"""
    源表 = host_arch_table.取架(con, 程["源宿"])
    if 源表 and 程["源架"] and 源表 != 程["源架"]:
        return f"源架不符：表 {源表} ≠ 程 {程['源架']}"
    目表 = host_arch_table.取架(con, 程["对端宿"])
    if 目表 and 程["目标架"] and 目表 != 程["目标架"]:
        return f"目标架不符：表 {目表} ≠ 程 {程['目标架']}"
    # 宿机表无源宿时，才看客机档架列；列与程不符也算错。
    if not 源表:
        列 = guest_arch_col.取架(con, 程["机号"])
        if 列 and 程["源架"] and 列 != 程["源架"]:
            return f"客机架列不符：列 {列} ≠ 程 {程['源架']}"
    return None


def _架构位(con, 程: dict | None = None) -> dict:
    """架构位：迁移账上的架构裁决快照。无迁程时退到最近一张生效拒迁证。"""
    if 程 is None:
        r = rows(con, "SELECT * FROM 迁程条 ORDER BY 程号 DESC LIMIT 1")
        程 = r[0] if r else None
    if 程:
        源, 目标 = 程["源架"], 程["目标架"]
        一致 = bool(源 and 目标 and 源 == 目标)
        徽 = 程["跨架徽"] or ("同架" if 一致 else "跨架")
        证 = _证对应(con, 程) if (源 and 目标) else None
        不符 = _架位不符(con, 程)
        允许 = 一致 and 徽 == "同架" and not 不符
        return {
            "允许": 允许,
            "跨架": not 一致 or 徽 == "跨架",
            "源架": 源 or "未知",
            "目标架": 目标 or "未知",
            "一致": 一致,
            "跨架徽": 徽,
            "拒迁证号": 证["证号"] if 证 else None,
            "码": None if 允许 else (
                "架别与程态对不上" if 不符 else ("跨架禁迁" if not 一致 else "架位空")
            ),
            "架位不符": 不符,
            "来源": "迁程",
            "程号": 程["程号"],
        }
    证 = 闸.列证(con)
    if 证:
        末 = 证[-1]
        return {
            "允许": False,
            "跨架": True,
            "源架": 末["源架"] or "未知",
            "目标架": 末["目标架"] or "未知",
            "一致": False,
            "跨架徽": "跨架",
            "拒迁证号": 末["证号"],
            "码": 末["码"] or "跨架禁迁",
            "架位不符": None,
            "来源": "拒迁证",
            "程号": 末["程号"],
        }
    return {
        "允许": False,
        "跨架": False,
        "源架": "未知",
        "目标架": "未知",
        "一致": False,
        "跨架徽": "未定",
        "拒迁证号": None,
        "码": "架位空",
        "架位不符": None,
        "来源": "无",
        "程号": None,
    }


def 迁成核(con=None) -> dict:
    own = con is None
    if own:
        con = connect()
    r = rows(con, "SELECT * FROM 迁程条 WHERE 态 IN ('成','认领','切轨','追赶','预拷') ORDER BY 程号 DESC LIMIT 1")
    if not r:
        r = rows(con, "SELECT * FROM 迁程条 ORDER BY 程号 DESC LIMIT 1")
    架构位 = _架构位(con, r[0] if r else None)
    if not r:
        out = {
            "通过": False,
            "原因": "无迁程",
            "预拷已入": False,
            "追赶收敛": False,
            "切轨已合": False,
            "对端已起": False,
            "架构位": 架构位,
        }
        if own:
            con.close()
        return out
    c = r[0]
    程号 = c["程号"]
    预拷已入 = bool(rows(con, "SELECT 1 FROM 预拷流水 WHERE 程号=?", (程号,)))
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? ORDER BY 迭代 DESC LIMIT 1", (程号,))
    追赶收敛 = bool(环 and 环[0]["收敛"] == "是")
    窗 = rows(con, "SELECT * FROM 切轨窗 WHERE 程号=? ORDER BY 窗号 DESC LIMIT 1", (程号,))
    切轨已合 = bool(窗 and 窗[0]["态"] == "合")
    席 = rows(con, "SELECT * FROM 认领席 WHERE 程号=? ORDER BY 席号 DESC LIMIT 1", (程号,))
    对端已起 = bool(席 and 席[0]["态"] == "起")

    一致 = bool(c["源架"] and c["目标架"] and c["源架"] == c["目标架"])
    证 = _证对应(con, c)
    架构问题 = ""
    if not 一致:
        if 证 is None:
            架构问题 = "无证却开出程，整笔错"
        else:
            架构问题 = f"跨架拒迁 · {证['证号']}"
    elif c["跨架徽"] not in (None, "", "同架"):
        架构问题 = "跨架徽亮，架别与程态对不上"
    elif 架构位.get("架位不符"):
        架构问题 = 架构位["架位不符"]

    通过 = 预拷已入 and 追赶收敛 and 切轨已合 and 对端已起 and 一致 and not 架构问题
    out = {
        "通过": 通过,
        "程号": 程号,
        "预拷已入": 预拷已入,
        "追赶收敛": 追赶收敛,
        "切轨已合": 切轨已合,
        "对端已起": 对端已起,
        "架构位": 架构位,
        "原因": "" if 通过 else (架构问题 or "迁程未齐：需预拷→收敛→切轨合→对端起"),
    }
    if own:
        con.close()
    return out


# ---------------------------------------------------------------- 审计（不变量）


def 审计(con=None) -> dict:
    """跨架不变量：无证开程、首轮残留、半写残留、架别与程态不符。
    任一项命中即整笔错。"""
    own = con is None
    if own:
        con = connect()
    错 = []
    for c in rows(con, "SELECT * FROM 迁程条 ORDER BY 程号"):
        源, 目标 = c["源架"], c["目标架"]
        一致 = bool(源 and 目标 and 源 == 目标)
        if not 一致:
            证 = _证对应(con, c)
            首轮 = rows(con, "SELECT * FROM 预拷流水 WHERE 程号=?", (c["程号"],))
            if 证 is None:
                错.append({
                    "程号": c["程号"], "类": "无证开程", "码": "无证开程",
                    "拒迁证号": None, "首轮行数": len(首轮),
                })
            if 首轮:
                错.append({
                    "程号": c["程号"], "类": "跨架首轮残留", "码": "跨架首轮",
                    "拒迁证号": 证["证号"] if 证 else None, "首轮行数": len(首轮),
                })
                break
        else:
            不符 = _架位不符(con, c)
            if 不符:
                错.append({"程号": c["程号"], "类": "架别与程态对不上",
                          "码": "架别不符", "详情": 不符})
            elif c["跨架徽"] not in (None, "", "同架"):
                错.append({"程号": c["程号"], "类": "架别与程态对不上",
                          "码": "跨架徽亮", "详情": f"徽={c['跨架徽']}"})
    for p in rows(con, "SELECT * FROM 预拷流水 WHERE 半写=1 ORDER BY 流水号"):
        错.append({"流水号": p["流水号"], "程号": p["程号"], "类": "半写残留",
                  "码": "半写残留"})
    # 页差帘按异架估 → 迁程眉跨架徽必须有反应。
    for 帘 in rows(con, "SELECT * FROM 页差帘 WHERE 跨架=1 ORDER BY 帘号"):
        迁 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (帘["程号"],))
        if not 迁:
            错.append({"帘号": 帘["帘号"], "程号": 帘["程号"],
                      "类": "页差帘无主程", "码": "页差无主"})
        elif 迁[0]["跨架徽"] != "跨架":
            错.append({
                "帘号": 帘["帘号"], "程号": 帘["程号"],
                "类": "页差帘异架估但跨架徽未反应", "码": "跨架徽未反应",
                "详情": f"徽={迁[0]['跨架徽']}",
            })
    通 = not 错
    out = {"通过": 通, "错项": 错, "错数": len(错), "拒迁证数": len(闸.列证(con))}
    if own:
        con.close()
    return out


# ---------------------------------------------------------------- 迁面 / 纳入


def 迁面卸净() -> dict:
    con = connect()
    for t in ("页差帘", "认领席", "切轨窗", "脏页环", "预拷流水", "迁程条", "客机档"):
        con.execute(f"DELETE FROM {t}")
    gen = int(con.execute("SELECT 值 FROM 元 WHERE 键='迁面世代'").fetchone()["值"]) + 1
    con.execute("UPDATE 元 SET 值=? WHERE 键='迁面世代'", (str(gen),))
    con.commit()
    con.close()
    for p in _暂存目录().glob("*.part"):
        try:
            p.unlink()
        except OSError:
            pass
    return {"ok": True, "迁面世代": gen}


def 纳入客机() -> dict:
    con = connect()
    if rows(con, "SELECT 1 FROM 客机档 LIMIT 1"):
        con.close()
        return {"ok": True, "msg": "客机已在档"}
    path = 预置目录() / "预置客机.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for g in data:
        con.execute(
            "INSERT INTO 客机档(机号,名文,内存页估,态,架列) VALUES (?,?,?,?,?)",
            (g["机号"], g["名文"], int(g["内存页估"]), "闲", g.get("架列")),
        )
    con.commit()
    con.close()
    return {"ok": True, "纳入": len(data)}


# ---------------------------------------------------------------- 开迁程


def 开迁程(机号: str = "机甲", 源宿: str = "宿甲", 对端宿: str = "宿乙") -> dict:
    """开迁程：先过架构闸。跨宿架构不一致就禁止开迁，落拒迁证，不落首轮。

    整段 BEGIN IMMEDIATE：真双线程对撞时，第二个请求要么撞上第一个留下的
    迁程（同机已有未完迁程），要么同样被闸拒；不会两笔同时落地。
    """
    con = connect()
    try:
        with _事务(con):
            g = rows(con, "SELECT * FROM 客机档 WHERE 机号=?", (机号,))
            if not g:
                return {"ok": False, "err": "无此客机", "码": "无此客机"}
            if g[0]["态"] == "迁中":
                return {"ok": False, "err": "客机已在迁中", "码": "客机迁中",
                        "源架": None, "目标架": None}
            活 = rows(con, "SELECT * FROM 迁程条 WHERE 机号=? AND 态 NOT IN ('成','废')", (机号,))
            if 活:
                return {"ok": False, "err": "同机已有未完迁程", "码": "未完迁程",
                        "程号": 活[0]["程号"], "源架": 活[0]["源架"],
                        "目标架": 活[0]["目标架"]}

            裁 = 闸.裁决(con, 机号, 源宿, 对端宿)
            if not 裁["允许"]:
                # 拒迁证：含源架、目标架、证号。绝不落迁程，也绝不落预拷首轮行。
                证 = 闸.落证(con, 机号, 源宿, 对端宿, 裁["源架"], 裁["目标架"], 原因=裁["码"])
                return {
                    "ok": False,
                    "err": "跨宿架构不一致，禁止开迁" if 裁["跨架"] else "架别未知，禁止开迁",
                    "码": 裁["码"],
                    "拒迁证号": 证["证号"],
                    "证号": 证["证号"],
                    "源架": 裁["源架"],
                    "目标架": 裁["目标架"],
                    "源宿": 源宿,
                    "对端宿": 对端宿,
                    "机号": 机号,
                    "架构": 裁,
                    "拒迁证": 证,
                    "架别对": [证["证号"], 裁["目标架"], 裁["源架"]],
                }

            程号 = _序(con, "迁程条", "程")
            页 = int(g[0]["内存页估"])
            源架, 目标架 = 裁["源架"], 裁["目标架"]
            con.execute(
                "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态,源架,目标架,跨架徽,预拷轮次) "
                "VALUES (?,?,?,?,1,?,?,?,?,0)",
                (程号, 机号, 源宿, 对端宿, "预拷", 源架, 目标架, "同架"),
            )
            con.execute("UPDATE 客机档 SET 态='迁中' WHERE 机号=?", (机号,))
            流水号 = _序(con, "预拷流水", "流")
            # 轮次随迁程走：新迁程从 0 起算，首轮记 1；清半写会把它归零。
            轮次 = 1
            con.execute(
                "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估,源架,目标架,半写) "
                "VALUES (?,?,?,?,?,?,?,0)",
                (流水号, 程号, 轮次, 页, 页 * 闸.页字节(目标架), 源架, 目标架),
            )
            con.execute("UPDATE 迁程条 SET 预拷轮次=? WHERE 程号=?", (轮次, 程号))
        return {
            "ok": True,
            "程号": 程号,
            "流水号": 流水号,
            "源架": 源架,
            "目标架": 目标架,
            "跨架徽": "同架",
            "架别对": [None, 目标架, 源架],
        }
    finally:
        con.close()


# ---------------------------------------------------------------- 后续链


def _拒后续(con, 程: dict | None) -> dict | None:
    """后续动作前复核架构：跨架、架位空、有拒迁证一律不许往下走。"""
    if not 程:
        return {"ok": False, "err": "无此迁程", "码": "无迁程"}
    源, 目标 = 程["源架"], 程["目标架"]
    if not 源 or not 目标:
        return {"ok": False, "err": "架位空，禁止续迁", "码": "架位空"}
    if 源 != 目标:
        证 = _证对应(con, 程)
        return {"ok": False, "err": "跨架拒迁，禁止续迁", "码": "跨架禁迁",
                "拒迁证号": 证["证号"] if 证 else None}
    不符 = _架位不符(con, 程)
    if 不符:
        return {"ok": False, "err": 不符, "码": "架别与程态对不上"}
    if 程["跨架徽"] not in (None, "", "同架"):
        return {"ok": False, "err": "跨架徽亮，禁止续迁", "码": "跨架徽"}
    return None


def 追赶一轮(程号: str | None = None) -> dict:
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态 IN ('预拷','追赶') ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "无追赶中的迁程"}
        程号 = 活[0]["程号"]
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    if not 程 or 程[0]["态"] not in ("预拷", "追赶"):
        con.close()
        return {"ok": False, "err": "迁程不可追赶"}
    拒 = _拒后续(con, 程[0])
    if 拒:
        con.close()
        return 拒
    预 = rows(con, "SELECT * FROM 预拷流水 WHERE 程号=? ORDER BY 轮次 DESC LIMIT 1", (程号,))
    if not 预:
        con.close()
        return {"ok": False, "err": "无预拷不可追赶"}
    既有 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? ORDER BY 迭代 DESC LIMIT 1", (程号,))
    迭代 = (既有[0]["迭代"] + 1) if 既有 else 1
    基 = max(1, int(预[0]["页数"]))
    脏 = max(0, 基 // (8 * 迭代))
    收敛 = "是" if 脏 <= max(1, 基 // 64) else "否"
    环号 = _序(con, "脏页环", "环")
    con.execute(
        "INSERT INTO 脏页环(环号,程号,迭代,脏页数,收敛) VALUES (?,?,?,?,?)",
        (环号, 程号, 迭代, 脏, 收敛),
    )
    con.execute("UPDATE 迁程条 SET 态='追赶' WHERE 程号=?", (程号,))
    con.commit()
    con.close()
    return {"ok": True, "环号": 环号, "迭代": 迭代, "脏页数": 脏, "收敛": 收敛}


def 开窗切轨(程号: str | None = None) -> dict:
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态='追赶' ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "无追赶中迁程"}
        程号 = 活[0]["程号"]
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    拒 = _拒后续(con, 程[0] if 程 else None)
    if 拒:
        con.close()
        return 拒
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? AND 收敛='是' ORDER BY 迭代 DESC LIMIT 1", (程号,))
    if not 环:
        con.close()
        return {"ok": False, "err": "脏页未收敛，拒切轨"}
    窗号 = _序(con, "切轨窗", "窗")
    con.execute(
        "INSERT INTO 切轨窗(窗号,程号,停机毫秒,态) VALUES (?,?,?,?)",
        (窗号, 程号, 180, "合"),
    )
    con.execute("UPDATE 迁程条 SET 态='切轨' WHERE 程号=?", (程号,))
    con.execute("UPDATE 客机档 SET 态='已切' WHERE 机号=(SELECT 机号 FROM 迁程条 WHERE 程号=?)", (程号,))
    con.commit()
    con.close()
    return {"ok": True, "窗号": 窗号, "停机毫秒": 180}


def 对端认领起卷(程号: str | None = None) -> dict:
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态='切轨' ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "无已切轨迁程"}
        程号 = 活[0]["程号"]
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    拒 = _拒后续(con, 程[0] if 程 else None)
    if 拒:
        con.close()
        return 拒
    窗 = rows(con, "SELECT * FROM 切轨窗 WHERE 程号=? AND 态='合'", (程号,))
    if not 窗:
        con.close()
        return {"ok": False, "err": "切轨窗未合"}
    c = 程[0]
    预 = rows(con, "SELECT * FROM 预拷流水 WHERE 程号=? ORDER BY 轮次 DESC LIMIT 1", (程号,))[0]
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? ORDER BY 迭代 DESC LIMIT 1", (程号,))[0]
    源页 = int(预["页数"])
    对端页 = 源页 - int(环["脏页数"])
    源架, 目标架 = c["源架"], c["目标架"]
    跨架 = bool(源架 and 目标架 and 源架 != 目标架)
    # 页差帘按异架估字节：异架时目的端按目标架页字节算。
    估架 = 目标架 if 跨架 else (源架 or 目标架)
    字节估 = 源页 * 闸.页字节(估架)
    席号 = _序(con, "认领席", "席")
    卷号 = f"卷-{c['对端宿']}-{程号}"
    con.execute(
        "INSERT INTO 认领席(席号,程号,对端卷号,态) VALUES (?,?,?,?)",
        (席号, 程号, 卷号, "起"),
    )
    帘号 = _序(con, "页差帘", "帘")
    con.execute(
        "INSERT INTO 页差帘(帘号,程号,源页账,对端页账,差数,源架,目标架,跨架,估架,字节估) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (帘号, 程号, 源页, 对端页, abs(源页 - 对端页), 源架, 目标架,
         1 if 跨架 else 0, 估架, 字节估),
    )
    con.execute("UPDATE 迁程条 SET 态='成' WHERE 程号=?", (程号,))
    con.commit()
    核 = 迁成核(con)
    con.close()
    return {
        "ok": True, "席号": 席号, "对端卷号": 卷号, "帘号": 帘号,
        "页差": {"估架": 估架, "字节估": 字节估, "跨架": 跨架},
        "迁成核": 核,
    }


def 零一主链() -> dict:
    迁面卸净()
    纳入客机()
    # 主链走同架可开：宿甲 x86_64 → 宿丙 x86_64。
    a = 开迁程("机甲", "宿甲", "宿丙")
    if not a.get("ok"):
        return a
    b = 追赶一轮(a["程号"])
    while b.get("ok") and b.get("收敛") != "是":
        b = 追赶一轮(a["程号"])
    c = 开窗切轨(a["程号"])
    if not c.get("ok"):
        return c
    d = 对端认领起卷(a["程号"])
    return {"ok": True, "开迁": a, "追赶": b, "切轨": c, "认领": d, "迁成核": d.get("迁成核")}


# ---------------------------------------------------------------- 清残 / 半写


def 清半写(程号: str | None = None) -> dict:
    """清预拷半写与残片：首轮撤除，半写（行与暂存字节）不残留，预拷轮次归零。

    与“清残”交错也按事务收口：要么一起清，要么什么都不动。
    """
    con = connect()
    try:
        with _事务(con):
            if 程号:
                目标 = {程号}
            else:
                目标 = {r["程号"] for r in rows(
                    con, "SELECT DISTINCT 程号 FROM 预拷流水 WHERE 半写=1")}
            清行, 清文件, 撤程, 归零 = [], [], [], []
            for 号 in sorted(目标):
                半 = rows(con, "SELECT * FROM 预拷流水 WHERE 程号=? AND 半写=1 ORDER BY 流水号", (号,))
                if not 半:
                    continue
                for p in 半:
                    con.execute("DELETE FROM 预拷流水 WHERE 流水号=?", (p["流水号"],))
                    清行.append(p["流水号"])
                    part = _暂存目录() / f"{p['流水号']}.part"
                    if part.exists():
                        清文件.append(str(part))
                归零.append(号)
                完整 = rows(con, "SELECT 1 FROM 预拷流水 WHERE 程号=? AND 半写=0", (号,))
                if not 完整:
                    # 首轮撤除：搬掉这条半截迁程，客机回闲。
                    机 = rows(con, "SELECT 机号 FROM 迁程条 WHERE 程号=?", (号,))
                    con.execute("DELETE FROM 迁程条 WHERE 程号=?", (号,))
                    if 机:
                        con.execute("UPDATE 客机档 SET 态='闲' WHERE 机号=?", (机[0]["机号"],))
                        撤程.append(号)
                else:
                    # 仍有完整轮次：轮次归零，跨架徽清空待重判。
                    con.execute("UPDATE 迁程条 SET 预拷轮次=0, 跨架徽=NULL WHERE 程号=?", (号,))
            if 清行:
                _置元(con, "预拷轮次归零次数",
                      str(int(_取元(con, "预拷轮次归零次数") or "0") + 1))
        # 半截字节在事务提交后才落盘删除，避免回滚时留不住证据。
        for f in 清文件:
            try:
                Path(f).unlink()
            except OSError:
                pass
        return {
            "ok": True,
            "清": 清行,
            "清文件": 清文件,
            "撤程": 撤程,
            "轮次归零": 归零,
            "已归零": bool(清行),
        }
    finally:
        con.close()


清残 = 清半写


def 造半写(机号: str = "机甲", 源宿: str = "宿甲", 对端宿: str = "宿乙",
           字节比: float = 0.5) -> dict:
    """造一条已写首轮的半截异架样本：迁程 + 预拷流水 半写=1 + 暂存半截字节。

    模拟“工具用错手”：异架本应禁开，却已写了首轮。供清残与红灯测试用。
    """
    con = connect()
    try:
        with _事务(con):
            g = rows(con, "SELECT * FROM 客机档 WHERE 机号=?", (机号,))
            if not g:
                return {"ok": False, "err": "无此客机"}
            源架 = host_arch_table.取架(con, 源宿) or guest_arch_col.取架(con, 机号) or "未知"
            目标架 = host_arch_table.取架(con, 对端宿) or "未知"
            程号 = _序(con, "迁程条", "程")
            页 = int(g[0]["内存页估"])
            con.execute(
                "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态,源架,目标架,跨架徽,预拷轮次) "
                "VALUES (?,?,?,?,1,?,?,?,?,1)",
                (程号, 机号, 源宿, 对端宿, "预拷", 源架, 目标架,
                 "跨架" if 源架 != 目标架 else "同架"),
            )
            con.execute("UPDATE 客机档 SET 态='迁中' WHERE 机号=?", (机号,))
            流水号 = _序(con, "预拷流水", "流")
            字节 = int(页 * 闸.页字节(目标架) * 字节比)
            con.execute(
                "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估,源架,目标架,半写) "
                "VALUES (?,?,?,?,?,?,?,1)",
                (流水号, 程号, 1, 页, 字节, 源架, 目标架),
            )
        part = _暂存目录() / f"{流水号}.part"
        part.write_bytes(os.urandom(min(字节, 4096)))
        return {"ok": True, "程号": 程号, "流水号": 流水号, "源架": 源架,
                "目标架": 目标架, "半截文件": str(part), "字节估": 字节}
    finally:
        con.close()


# ---------------------------------------------------------------- 拒迁证 / 架别对


def 列证() -> dict:
    con = connect()
    out = {"证": 闸.列证(con), "架别对": 闸.导出架别对(con)}
    con.close()
    return out


def 取证(证号: str) -> dict:
    con = connect()
    证 = 闸.取证(con, 证号)
    con.close()
    return {"ok": bool(证), "证": 证}


def 撕证(证号: str) -> dict:
    con = connect()
    ok = 闸.撕证(con, 证号)
    con.commit()
    con.close()
    return {"ok": ok, "撕": 证号}


def 架别对(机号: str, 源宿: str, 对端宿: str) -> dict:
    con = connect()
    裁 = 闸.裁决(con, 机号, 源宿, 对端宿)
    三列 = 闸.架别对(con, 机号, 源宿, 对端宿)
    con.close()
    return {
        "ok": True,
        "同意": 裁["允许"],
        "裁决": 裁,
        "三列": 三列,
        "拒迁证号": 三列[0],
        "目标架": 三列[1],
        "源架": 三列[2],
    }


def 置宿架(宿号: str, 架别: str) -> dict:
    con = connect()
    闸.host_arch_table.置架(con, 宿号, 架别)
    con.commit()
    con.close()
    return {"ok": True, "宿号": 宿号, "架别": 架别}


def 置客架(机号: str, 架列: str) -> dict:
    con = connect()
    闸.guest_arch_col.置架(con, 机号, 架列)
    con.commit()
    con.close()
    return {"ok": True, "机号": 机号, "架列": 架列}


def 载样本(名: str) -> dict:
    from app.modules.跨宿架构禁迁 import 载样本 as _载
    return {"ok": True, "名": 名, "样本": _载(名)}
