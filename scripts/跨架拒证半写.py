"""跨架拒证半写：首轮字节写到中途杀进程，首轮撤除，半写不残留。

用法：
    python scripts/跨架拒证半写.py [--数据目录 DIR]

流程：
1. 造一条异架已写首轮的半截样本（迁程 + 预拷流水 半写=1 + 暂存 .part）；
2. 在首轮写到中途、进程被杀的时点，清半写（相当于重启后的收口）；
3. 断言：首轮撤除、暂存半写清空、预拷流水无半写行、轮次归零；
4. 改同架再开为绿，撕掉拒证再开异架为红。
退出码 0 表示收口成立。
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def 主(数据目录: str) -> int:
    os.environ["数据目录"] = 数据目录
    os.environ.setdefault("预置目录", str(ROOT / "fixtures"))

    from app import service
    from app.db import connect, rows
    from app.seed import 初始化库

    初始化库()
    service.纳入客机()

    ok = True

    # 1) 造半截：异架已写首轮，写到一半。
    半 = service.造半写("机甲", "宿甲", "宿乙", 字节比=0.5)
    if not 半.get("ok"):
        print(f"[失败] 造半写失败: {半}")
        return 1
    暂存 = Path(半["半截文件"])
    if not 暂存.exists():
        print("[失败] 半截字节没落盘")
        ok = False

    con = connect()
    流水 = rows(con, "SELECT * FROM 预拷流水 WHERE 半写=1")
    con.close()
    if len(流水) != 1:
        print(f"[失败] 应有 1 条半写流水，实为 {len(流水)}")
        ok = False

    # 2) 进程杀点：写到中途不做完，直接清残收口。
    收 = service.清半写()
    if not 收.get("ok") or not 收.get("已归零"):
        print(f"[失败] 清半写未收口: {收}")
        ok = False
    if 暂存.exists():
        print(f"[失败] 暂存半写仍残留: {暂存}")
        ok = False

    # 3) 首轮撤除，无半写行，无迁程残片。
    con = connect()
    残流 = rows(con, "SELECT * FROM 预拷流水")
    残程 = rows(con, "SELECT * FROM 迁程条")
    审计 = service.审计(con)
    con.close()
    if 残流:
        print(f"[失败] 预拷流水仍有残留: {残流}")
        ok = False
    if 残程:
        print(f"[失败] 迁程条仍有残留: {残程}")
        ok = False
    if not 审计["通过"]:
        print(f"[失败] 审计未过: {审计}")
        ok = False

    # 4) 改同架再开为绿。
    绿 = service.开迁程("机甲", "宿甲", "宿丙")
    if not 绿.get("ok"):
        print(f"[失败] 同架再开未绿: {绿}")
        ok = False

    # 5) 撕掉拒证再开异架为红，且补新证。
    红1 = service.开迁程("机乙", "宿甲", "宿乙")  # 机乙未迁中
    if 红1.get("ok") is not False or not 红1.get("拒迁证号"):
        print(f"[失败] 异架开迁未拒: {红1}")
        ok = False
    证号 = 红1.get("拒迁证号")
    service.撕证(证号)
    红2 = service.开迁程("机乙", "宿甲", "宿乙")
    if 红2.get("ok") is not False or not 红2.get("拒迁证号"):
        print(f"[失败] 撕证后再开未红: {红2}")
        ok = False
    if 红2.get("拒迁证号") == 证号:
        print("[失败] 撕证后再开沿用了旧证号")
        ok = False

    print("通过：首轮撤除，半写不残留，轮次归零，同架绿、撕证后异架红。"
          if ok else "失败：半写收口未成立。")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="跨架拒证半写")
    ap.add_argument("--数据目录", default=None)
    a = ap.parse_args()
    d = a.数据目录 or tempfile.mkdtemp(prefix="跨架半写-")
    return 主(d)


if __name__ == "__main__":
    raise SystemExit(main())
