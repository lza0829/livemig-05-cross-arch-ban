# 活迁 · livemig

预拷页入轨 → 脏页追赶 → 停机切轨 → 对端起卷认领 → 迁移账与页账对拍

跨宿架构禁迁：源架与目标架不一致就禁止开迁，落拒迁证（拒迁证号、源架、目标架），
且预拷流水不出现首轮行。同架才可开；表禁优先于客机档架列。

- 前端 http://127.0.0.1:7950
- 接口 http://127.0.0.1:12950

## 空桩落地

- `backend/app/modules/跨宿架构禁迁/cross_arch_gate.py` — 架构闸、拒迁证、架别对导出
- `backend/app/modules/跨宿架构禁迁/host_arch_table.py` — 宿机表 宿号→架别
- `backend/app/modules/跨宿架构禁迁/guest_arch_col.py` — 客机档架列 机号→架别

## 测试与脚本

```bash
cd backend && python -m pytest -q
python scripts/跨架双开对撞.py      # 双异架开迁，必须失败闭
python scripts/跨架拒证半写.py      # 首轮半写撤除、轮次归零
```

