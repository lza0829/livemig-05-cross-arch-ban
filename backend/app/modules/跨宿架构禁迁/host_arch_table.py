"""宿机表：宿号 → 架别。跨宿开迁的架构基准。"""

from __future__ import annotations

from app.db import rows


def 置架(con, 宿号: str, 架别: str) -> None:
    con.execute(
        "INSERT INTO 宿机表(宿号,架别) VALUES (?,?) "
        "ON CONFLICT(宿号) DO UPDATE SET 架别=excluded.架别",
        (宿号, 架别),
    )


置 = 置架
置宿架 = 置架
写架 = 置架


def 取架(con, 宿号: str) -> str | None:
    r = rows(con, "SELECT 架别 FROM 宿机表 WHERE 宿号=?", (宿号,))
    return r[0]["架别"] if r else None


取 = 取架
读架 = 取架


def 在表(con, 宿号: str) -> bool:
    return bool(rows(con, "SELECT 1 FROM 宿机表 WHERE 宿号=?", (宿号,)))


def 列宿(con) -> list[dict]:
    return rows(con, "SELECT 宿号,架别 FROM 宿机表 ORDER BY 宿号")


列 = 列宿
列架 = 列宿
导出 = 列宿
