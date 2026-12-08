"""跨架双开对撞：两个异架开迁同时落地，必须失败闭。

用法：
    python scripts/跨架双开对撞.py [--数据目录 DIR]

行为：
- 起真双线程，用一个 Barrier 同时打开发迁程（两个不同客机、两条异架路线）；
- 两条都应被架构闸拒，且各自落一张拒迁证；
- 迁程条与预拷流水一行不得落地（失败闭，不半开）；
- 同机再对撞一次：至多一条迁程，另一线程必须失败，不会两笔同时开。
退出码 0 表示失败闭成立。
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _准备(数据目录: str) -> None:
    from app.seed import 初始化库
    from app import service

    初始化库()
    服务 = service.纳入客机()
    assert 服务["ok"], 服务


def _双开异架(数据目录: str, 机号: str, 源宿: str, 对端宿: str, 结果: list, 位: int, 栅) -> None:
    # 子线程里重新绑定环境，保证各线程各连各的库（同文件）。
    os.environ["数据目录"] = 数据目录
    from app import service

    栅.wait()
    try:
        结果[位] = service.开迁程(机号, 源宿, 对端宿)
    except Exception as e:  # noqa: BLE001 - 对撞里任何异常都算失败闭
        结果[位] = {"ok": False, "err": f"{type(e).__name__}: {e}", "码": "异常"}


def 主(数据目录: str) -> int:
    os.environ["数据目录"] = 数据目录
    _准备(数据目录)

    # 第一场：两条异架路线同时开。
    结果: list = [None, None]
    栅 = threading.Barrier(2)
    线程 = [
        threading.Thread(target=_双开异架, args=(数据目录, "机甲", "宿甲", "宿乙", 结果, 0, 栅)),
        threading.Thread(target=_双开异架, args=(数据目录, "机乙", "宿甲", "宿乙", 结果, 1, 栅)),
    ]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join()

    from app.db import connect, rows

    con = connect()
    迁程 = rows(con, "SELECT * FROM 迁程条")
    预拷 = rows(con, "SELECT * FROM 预拷流水")
    证 = rows(con, "SELECT * FROM 拒迁证")
    con.close()

    ok = True
    for i, r in enumerate(结果):
        if not r or r.get("ok") is not False:
            print(f"[红灯失守] 线程{i} 竟开出了迁程: {r}")
            ok = False
        elif not r.get("拒迁证号"):
            print(f"[红灯失守] 线程{i} 拒了却没给拒迁证号: {r}")
            ok = False
    if 迁程:
        print(f"[红灯失守] 异架对撞落下 {len(迁程)} 条迁程: {迁程}")
        ok = False
    if 预拷:
        print(f"[红灯失守] 异架对撞落下 {len(预拷)} 条预拷首轮: {预拷}")
        ok = False
    if len(证) < 2:
        print(f"[红灯失守] 拒迁证不足 2 张: {len(证)}")
        ok = False

    # 第二场：同一客机同架并开，至多一条落地。
    结果2: list = [None, None]
    栅2 = threading.Barrier(2)
    线程2 = [
        threading.Thread(target=_双开异架, args=(数据目录, "机甲", "宿甲", "宿丙", 结果2, 0, 栅2)),
        threading.Thread(target=_双开异架, args=(数据目录, "机甲", "宿甲", "宿丙", 结果2, 1, 栅2)),
    ]
    for t in 线程2:
        t.start()
    for t in 线程2:
        t.join()

    con = connect()
    迁程2 = rows(con, "SELECT * FROM 迁程条")
    con.close()
    if len(迁程2) != 1:
        print(f"[红灯失守] 同机对撞落了 {len(迁程2)} 条迁程（应恰 1 条）: {迁程2}")
        ok = False
    if sum(1 for r in 结果2 if r and r.get("ok")) != 1:
        print(f"[红灯失守] 同机对撞成功数应为 1: {结果2}")
        ok = False

    print("通过：跨架双开对撞失败闭，无迁程/无首轮残留。" if ok else "失败：对撞未闭。")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="跨架双开对撞")
    ap.add_argument("--数据目录", default=None)
    a = ap.parse_args()
    d = a.数据目录 or tempfile.mkdtemp(prefix="跨架对撞-")
    return 主(d)


if __name__ == "__main__":
    raise SystemExit(main())
