"""跨宿架构禁迁 · 闸、宿机表、客机架列、样本载入。

子模块：
- cross_arch_gate   架别裁决 / 拒迁证 / 架别对导出 / 跨架徽
- host_arch_table   宿机表（宿号 → 架别）
- guest_arch_col    客机档架列（机号 → 架别）
"""

from __future__ import annotations

import json

from app.seed import 预置目录
from app.modules.跨宿架构禁迁 import cross_arch_gate, guest_arch_col, host_arch_table

__all__ = ["载样本", "样例子目", "cross_arch_gate", "guest_arch_col", "host_arch_table"]

样例子目 = ("arch_ban_ok", "arch_ban_torn")


def 载样本(名: str) -> list[dict]:
    """载入 fixtures/<名>/*.json 样本。名取 arch_ban_ok / arch_ban_torn。"""
    目录 = 预置目录() / 名
    if not 目录.is_dir():
        return []
    out = []
    for p in sorted(目录.glob("*.json")):
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def 同架样本() -> list[dict]:
    return 载样本("arch_ban_ok")


def 异架半写样本() -> list[dict]:
    return 载样本("arch_ban_torn")
