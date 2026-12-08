from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app import service

api = APIRouter(prefix="/api")


class 开迁体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"


class 程号体(BaseModel):
    程号: str | None = None


class 证号体(BaseModel):
    证号: str


class 宿架体(BaseModel):
    宿号: str
    架别: str


class 客架体(BaseModel):
    机号: str
    架列: str


class 架别对体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"


class 半写体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"
    字节比: float = 0.5


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "活迁"}


@api.get("/总览")
def 总览():
    return service.总览()


@api.get("/迁成核")
def 迁成核():
    return service.迁成核()


@api.get("/审计")
def 审计():
    return service.审计()


@api.post("/迁面卸净")
def 迁面卸净():
    return service.迁面卸净()


@api.post("/纳入客机")
def 纳入客机():
    return service.纳入客机()


@api.post("/开迁程")
def 开迁程(body: 开迁体):
    return service.开迁程(body.机号, body.源宿, body.对端宿)


@api.post("/追赶一轮")
def 追赶一轮(body: 程号体 = 程号体()):
    return service.追赶一轮(body.程号)


@api.post("/开窗切轨")
def 开窗切轨(body: 程号体 = 程号体()):
    return service.开窗切轨(body.程号)


@api.post("/对端认领起卷")
def 对端认领起卷(body: 程号体 = 程号体()):
    return service.对端认领起卷(body.程号)


@api.post("/零一主链")
def 零一主链():
    return service.零一主链()


@api.post("/清半写")
def 清半写(body: 程号体 = 程号体()):
    return service.清半写(body.程号)


@api.post("/造半写")
def 造半写(body: 半写体):
    return service.造半写(body.机号, body.源宿, body.对端宿, body.字节比)


@api.get("/拒迁证")
def 列拒迁证():
    return service.列证()


@api.get("/拒迁证/{zheng}")
def 取证(zheng: str):
    return service.取证(zheng)


@api.post("/撕拒迁证")
def 撕拒迁证(body: 证号体):
    return service.撕证(body.证号)


@api.post("/架别对")
def 架别对(body: 架别对体):
    return service.架别对(body.机号, body.源宿, body.对端宿)


@api.post("/置宿架")
def 置宿架(body: 宿架体):
    return service.置宿架(body.宿号, body.架别)


@api.post("/置客架")
def 置客架(body: 客架体):
    return service.置客架(body.机号, body.架列)


@api.get("/样本/{name}")
def 样本(name: str):
    return service.载样本(name)
