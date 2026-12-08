"""客机档架列：客机 → 架别。宿机表缺架时的后备列。

注意：宿机表已禁时，此列不得把结果翻成允许（表禁优先）。
"""

from __future__ import annotations

from app.db import rows


def 置架(con, 机号: str, 架列: str) -> None:
    con.execute("UPDATE 客机档 SET 架列=? WHERE 机号=?", (架列, 机号))


置 = 置架
置客架 = 置架
写架 = 置架


def 取架(con, 机号: str) -> str | None:
    r = rows(con, "SELECT 架列 FROM 客机档 WHERE 机号=?", (机号,))
    return r[0]["架列"] if r else None


取 = 取架
读架 = 取架


def 列客架(con) -> list[dict]:
    return rows(con, "SELECT 机号,架列 FROM 客机档 ORDER BY 机号")


列 = 列客架
列架 = 列客架
导出 = 列客架
