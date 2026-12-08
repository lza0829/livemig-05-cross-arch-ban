"""跨宿架构闸：架构裁决、拒迁证、架别对导出。

规则：
- 源架取宿机表架别，宿机表缺项时退到客机档架列；
- 目标架取对端宿的宿机表架别；
- 源架与目标架不一致即禁止开迁，落拒迁证（含源架、目标架、拒迁证号）；
- 宿机表已禁时，客机档架列再“放行”也不算数：表禁优先，不得一边关闸一边放行。
"""

from __future__ import annotations

from app.db import rows
from app.modules.跨宿架构禁迁 import guest_arch_col, host_arch_table

# 常见架别的页字节，仅用于页差帘估字节（异架按目标架页字节估）。
架页字节 = {
    "x86_64": 4096,
    "aarch64": 16384,
    "ppc64le": 65536,
    "s390x": 4096,
    "riscv64": 4096,
}
默认页字节 = 4096
拒证前缀 = "跨架拒证"
错码 = "跨架禁迁"
无证码 = "无证开程"
架别未知码 = "架别未知"


def 页字节(架别: str | None) -> int:
    return 架页字节.get(架别 or "", 默认页字节)


def 取源架(con, 机号: str, 源宿: str) -> tuple[str | None, str]:
    """源架：宿机表优先；表无此宿时退到客机档架列。"""
    架 = host_arch_table.取架(con, 源宿)
    if 架:
        return 架, "宿机表"
    架 = guest_arch_col.取架(con, 机号)
    if 架:
        return 架, "客机档架列"
    return None, "无"


def 取目标架(con, 对端宿: str) -> tuple[str | None, str]:
    架 = host_arch_table.取架(con, 对端宿)
    if 架:
        return 架, "宿机表"
    return None, "无"


def 裁决(con, 机号: str, 源宿: str, 对端宿: str) -> dict:
    """只裁决不落库。返回是否允许、架别与来源。"""
    源架, 源来 = 取源架(con, 机号, 源宿)
    目标架, 目标来 = 取目标架(con, 对端宿)
    未知 = 源架 is None or 目标架 is None
    跨架 = bool(源架 and 目标架 and 源架 != 目标架)
    一致 = bool(源架 and 目标架 and 源架 == 目标架)
    允许 = 一致
    码 = None if 允许 else (架别未知码 if 未知 else 错码)
    return {
        "允许": 允许,
        "拒绝": not 允许,
        "源架": 源架 or "未知",
        "目标架": 目标架 or "未知",
        "一致": 一致,
        "跨架": 跨架 or 未知,
        "架别未知": 未知,
        "码": 码,
        "源架来源": 源来,
        "目标架来源": 目标来,
        "源宿": 源宿,
        "对端宿": 对端宿,
        "机号": 机号,
    }


校验 = 裁决
闸裁决 = 裁决


def _置元(con, 键: str, 值: str) -> None:
    con.execute(
        "INSERT INTO 元(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (键, 值),
    )


def 下一证号(con) -> str:
    r = rows(con, "SELECT 值 FROM 元 WHERE 键='拒迁证序'")
    n = int(r[0]["值"]) + 1 if r else 1
    _置元(con, "拒迁证序", str(n))
    return f"{拒证前缀}-{n:03d}"


def 落证(
    con,
    机号: str,
    源宿: str,
    对端宿: str,
    源架: str,
    目标架: str,
    程号: str | None = None,
    原因: str = 错码,
) -> dict:
    """写拒迁证。证要含源架、目标架、拒迁证号；不落迁程、不落预拷首轮。"""
    证号 = 下一证号(con)
    con.execute(
        "INSERT INTO 拒迁证(证号,程号,机号,源宿,对端宿,源架,目标架,态,码) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (证号, 程号, 机号, 源宿, 对端宿, 源架, 目标架, "生效", 原因),
    )
    return {
        "拒迁证号": 证号,
        "证号": 证号,
        "源架": 源架,
        "目标架": 目标架,
        "源宿": 源宿,
        "对端宿": 对端宿,
        "机号": 机号,
        "程号": 程号,
        "态": "生效",
        "码": 原因,
    }


发拒证 = 落证


def 拒绝开迁(con, 机号: str, 源宿: str, 对端宿: str) -> dict:
    """裁决后若拒迁则落证；返回统一的红灯体。"""
    裁 = 裁决(con, 机号, 源宿, 对端宿)
    if 裁["允许"]:
        return {"ok": True, "裁决": 裁}
    证 = 落证(
        con, 机号, 源宿, 对端宿, 裁["源架"], 裁["目标架"], 原因=裁["码"] or 错码
    )
    return {
        "ok": False,
        "err": "跨宿架构不一致，禁止开迁" if 裁["跨架"] else "架别未知，禁止开迁",
        "码": 裁["码"],
        "拒迁证号": 证["拒迁证号"],
        "证号": 证["拒迁证号"],
        "源架": 裁["源架"],
        "目标架": 裁["目标架"],
        "源宿": 源宿,
        "对端宿": 对端宿,
        "机号": 机号,
        "架构": 裁,
        "拒迁证": 证,
    }


def 列证(con, 态: str | None = None) -> list[dict]:
    if 态:
        return rows(con, "SELECT * FROM 拒迁证 WHERE 态=? ORDER BY 证号", (态,))
    return rows(con, "SELECT * FROM 拒迁证 ORDER BY 证号")


def 取证(con, 证号: str) -> dict | None:
    r = rows(con, "SELECT * FROM 拒迁证 WHERE 证号=?", (证号,))
    return r[0] if r else None


def 撕证(con, 证号: str) -> bool:
    cur = con.execute("DELETE FROM 拒迁证 WHERE 证号=?", (证号,))
    return cur.rowcount > 0


撕拒证 = 撕证


def 证符合(
    con, 机号: str, 源宿: str, 对端宿: str, 源架: str, 目标架: str
) -> dict | None:
    r = rows(
        con,
        "SELECT * FROM 拒迁证 WHERE 机号=? AND 源宿=? AND 对端宿=? "
        "AND 源架=? AND 目标架=? ORDER BY 证号 DESC LIMIT 1",
        (机号, 源宿, 对端宿, 源架, 目标架),
    )
    return r[0] if r else None


def 有证(con, 程: dict) -> dict | None:
    return 证符合(
        con,
        程.get("机号"),
        程.get("源宿"),
        程.get("对端宿"),
        程.get("源架") or "未知",
        程.get("目标架") or "未知",
    )


def 架别对(con, 机号: str, 源宿: str, 对端宿: str) -> list:
    """导出三列：拒迁证号、目标架、源架（无证时拒迁证号为 None）。"""
    裁 = 裁决(con, 机号, 源宿, 对端宿)
    证 = 证符合(con, 机号, 源宿, 对端宿, 裁["源架"], 裁["目标架"])
    证号 = 证["证号"] if 证 else None
    return [证号, 裁["目标架"], 裁["源架"]]


导出架别对三列 = 架别对
三列 = 架别对


def 导出架别对(con) -> list[dict]:
    """全部拒迁证的架别对，固定三列顺序：拒迁证号、目标架、源架。"""
    return [
        {"拒迁证号": r["证号"], "目标架": r["目标架"], "源架": r["源架"]}
        for r in 列证(con)
    ]


def 架别对表(con) -> list[dict]:
    """宿机表的架别对（宿号 → 架别），可导出。"""
    return host_arch_table.列宿(con)


def 架构一致(程: dict | None) -> bool:
    if not 程:
        return False
    源 = 程.get("源架")
    目标 = 程.get("目标架")
    return bool(源 and 目标 and 源 == 目标)


def 跨架(程: dict | None) -> bool:
    if not 程:
        return True
    源 = 程.get("源架")
    目标 = 程.get("目标架")
    q = 程.get("跨架徽")
    if q == "跨架":
        return True
    if 源 and 目标:
        return 源 != 目标
    return True


def 标徽(程: dict) -> str:
    """迁程眉的跨架徽：异架亮，同架灭。"""
    return "跨架" if 跨架(程) else "同架"
