"""入窑装载：坯批+工艺→窑位批，含窑位互斥与峰值门槛。"""
from __future__ import annotations

from datetime import datetime

from app.db import 连接, 初始化库
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 窑规 as 窑规服


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute("SELECT * FROM 入窑批 ORDER BY 装载于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 入窑批 WHERE 编号=?", (编号,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 装载(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    坯批编号 = str(payload.get("坯批编号") or "").strip()
    工艺编号 = str(payload.get("工艺编号") or "").strip()
    窑位 = str(payload.get("窑位") or "").strip()
    实测峰值 = int(payload.get("实测峰值") or 0)
    备注 = str(payload.get("备注") or "")
    if not all([编号, 坯批编号, 工艺编号, 窑位]):
        raise ValueError("编号坯批工艺窑位必填")
    坯 = 坯批服.详情(坯批编号)
    if not 坯:
        raise ValueError("坯批不存在")
    if 坯["状态"] != "待装":
        raise ValueError(f"坯批状态不可装：{坯['状态']}")
    # 入口闸：跨表联查旁路匣真终驳。即便有人静默把坯批拨回待装，
    # 终驳匣号仍把装载口关死，粉饰灯顶替不了终驳真值。
    from app.services import 旁路 as 旁路服
    if 旁路服.坯批终驳(坯批编号):
        raise ValueError("该坯批的旁路匣已终驳，重烧入口关死，禁止再装")
    工 = 工艺服.详情(工艺编号)
    if not 工:
        raise ValueError("工艺不存在")
    if 窑规服.整值("工艺启用才可装", 1) == 1 and 工["状态"] != "启用":
        raise ValueError("工艺已停用，拒装载")
    最低峰值 = 窑规服.整值("最低峰值温度", 1180)
    if 实测峰值 and 实测峰值 < 最低峰值:
        raise ValueError(f"实测峰值 {实测峰值} 低于窑规 {最低峰值}")
    if 实测峰值 and 实测峰值 < 工["峰值温度"] - 20:
        raise ValueError("实测峰值相对工艺峰值偏低超过容差")
    conn = 连接()
    try:
        if conn.execute("SELECT 1 FROM 入窑批 WHERE 编号=?", (编号,)).fetchone():
            raise ValueError("入窑批编号已存在")
        if 窑规服.整值("同窑位禁复装", 1) == 1:
            占 = conn.execute(
                "SELECT 编号 FROM 入窑批 WHERE 窑位=? AND 状态 IN ('在窑','待检')",
                (窑位,),
            ).fetchone()
            if 占:
                raise ValueError(f"窑位 {窑位} 已被 {占['编号']} 占用")
        现在 = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO 入窑批(编号,坯批编号,工艺编号,窑位,装载于,状态,实测峰值,备注) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (编号, 坯批编号, 工艺编号, 窑位, 现在, "在窑", 实测峰值 or 工["峰值温度"], 备注),
        )
        conn.execute("UPDATE 坯批 SET 状态=? WHERE 编号=?", ("在窑", 坯批编号))
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("入窑装载", 编号, f"{坯批编号}@{窑位}", 现在),
        )
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()


def 标待检(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 入窑批 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError("入窑批不存在")
        if row["状态"] != "在窑":
            raise ValueError("仅在窑可标待检")
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("待检", 编号))
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()



def 重烧资格(旁路编号: str) -> dict:
    """重烧闸只读真轨：终驳/已重烧匣关死，待处置匣可点。"""
    from app.services import 旁路 as B
    d = B.详情(旁路编号)
    if not d:
        raise ValueError("旁路不存在")
    return {
        "旁路编号": 旁路编号,
        "终驳": d["终驳"],
        "可重烧": d["可重烧"],
        "重烧入口": d["重烧入口"],
        "状态": d["状态"],
    }


def 重烧(旁路编号: str, payload: dict) -> dict:
    """真重烧口：终驳匣关死；未终驳匣放行并原子再装，同匣禁双重烧。"""
    from app.services import 旁路 as B

    d = B.断言可重烧(旁路编号)  # 终驳/已重烧/作废在此关死
    新编号 = str(payload.get("编号") or "").strip()
    窑位 = str(payload.get("窑位") or "").strip()
    备注 = str(payload.get("备注") or "重烧")
    if not 新编号 or not 窑位:
        raise ValueError("重烧编号与窑位必填")
    实测峰值 = int(payload.get("实测峰值") or 0)
    # 窑规读取会触发初始化库，必须在开写事务前完成，避免连接自锁
    禁复装 = 窑规服.整值("同窑位禁复装", 1) == 1

    conn = 连接()
    try:
        # 串行化并发抢写：拿写锁后复核，双重烧/终驳抢写都在此收敛
        conn.execute("BEGIN IMMEDIATE")
        闸 = conn.execute(
            "SELECT 状态, 终驳 FROM 旁路匣 WHERE 编号=?", (旁路编号,)
        ).fetchone()
        if not 闸:
            raise ValueError("旁路不存在")
        if int(闸["终驳"]) == 1 or 闸["状态"] == "已终驳":
            raise ValueError("匣已终驳，重烧入口关死")
        if 闸["状态"] == "已重烧":
            raise ValueError("该匣已重烧，禁止重复再装")
        旧入窑 = conn.execute(
            "SELECT * FROM 入窑批 WHERE 编号=?", (d["入窑编号"],)
        ).fetchone()
        if not 旧入窑:
            raise ValueError("原入窑批不存在")
        if conn.execute("SELECT 1 FROM 入窑批 WHERE 编号=?", (新编号,)).fetchone():
            raise ValueError("新入窑批编号已存在")
        if 禁复装:
            占 = conn.execute(
                "SELECT 编号 FROM 入窑批 WHERE 窑位=? AND 状态 IN ('在窑','待检')",
                (窑位,),
            ).fetchone()
            if 占:
                raise ValueError(f"窑位 {窑位} 已被 {占['编号']} 占用")
        现在 = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO 入窑批(编号,坯批编号,工艺编号,窑位,装载于,状态,实测峰值,备注) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                新编号,
                旧入窑["坯批编号"],
                旧入窑["工艺编号"],
                窑位,
                现在,
                "在窑",
                实测峰值 or 旧入窑["实测峰值"],
                备注,
            ),
        )
        conn.execute(
            "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("在窑", 旧入窑["坯批编号"])
        )
        conn.execute(
            "UPDATE 旁路匣 SET 状态=? WHERE 编号=?", ("已重烧", 旁路编号)
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("旁路重烧", 旁路编号, f"{旧入窑['编号']}→{新编号}@{窑位}", 现在),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return 详情(新编号) or {}
