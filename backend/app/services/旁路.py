"""裂窑旁路匣：色差/裂纹/峰值异常入匣，禁再贯验。

终驳匣号后重烧入口关死：终驳是持久化真值（旁路匣.终驳），
任何展示层/重烧口都以此真轨联查，不再粉饰可点；
旧的「可重烧粉饰」影只单列沉入 粉饰影归档 冷档，不回插活读。
"""
from __future__ import annotations

from datetime import datetime

from app.db import 连接, 初始化库
from app.services import 入窑 as 入窑服
from app.services import 窑规 as 窑规服


def _现() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _真值(row: dict) -> dict:
    """按终驳/匣态算重烧闸真值，展示层只读这份、不得自行粉饰。"""
    终驳 = int(row.get("终驳") or 0)
    状态 = row.get("状态") or ""
    关死 = 终驳 == 1 or 状态 in {"已重烧", "已作废"}
    row["可重烧"] = not 关死
    row["重烧入口"] = "关死" if 关死 else "可点"
    return row


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute("SELECT * FROM 旁路匣 ORDER BY 入匣于 DESC").fetchall()
        return [_真值(dict(r)) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    初始化库()
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 旁路匣 WHERE 编号=?", (编号,)).fetchone()
        return _真值(dict(row)) if row else None
    finally:
        conn.close()


def 入匣(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    原因 = str(payload.get("原因") or "").strip()
    备注 = str(payload.get("备注") or "")
    if not 编号 or not 入窑编号 or not 原因:
        raise ValueError("编号入窑原因必填")
    批 = 入窑服.详情(入窑编号)
    if not 批:
        raise ValueError("入窑批不存在")
    if 批["状态"] in {"旁路", "已出"}:
        raise ValueError(f"入窑批状态不可再入匣：{批['状态']}")
    conn = 连接()
    try:
        if conn.execute("SELECT 1 FROM 旁路匣 WHERE 编号=?", (编号,)).fetchone():
            raise ValueError("旁路编号已存在")
        现 = _现()
        conn.execute(
            "INSERT INTO 旁路匣(编号,入窑编号,原因,入匣于,状态,备注,终驳,粉饰归档) "
            "VALUES (?,?,?,?,?,?,0,0)",
            (编号, 入窑编号, 原因, 现, "待处置", 备注),
        )
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("旁路", 入窑编号))
        conn.execute(
            "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("旁路", 批["坯批编号"])
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("旁路入匣", 编号, 原因, 现),
        )
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()


def 是否已旁路(入窑编号: str) -> bool:
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 1 FROM 旁路匣 WHERE 入窑编号=? AND 状态!=?",
            (入窑编号, "已作废"),
        ).fetchone()
        return bool(row)
    finally:
        conn.close()


def 断言可贯验(入窑编号: str) -> None:
    if 窑规服.整值("旁路后禁贯验", 1) == 1 and 是否已旁路(入窑编号):
        raise ValueError("已入旁路匣，禁止出窑贯验")


def 匣终驳(旁路编号: str) -> bool:
    """真轨闸：匣是否已终驳。展示与装载都联查此值，不认粉饰灯。"""
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 终驳, 状态 FROM 旁路匣 WHERE 编号=?", (旁路编号,)
        ).fetchone()
        if not row:
            return False
        return int(row["终驳"]) == 1 or row["状态"] == "已终驳"
    finally:
        conn.close()


def 入窑终驳(入窑编号: str) -> bool:
    """跨表联查：该入窑批的旁路匣是否已终驳（静默直装也拦得住）。"""
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 终驳, 状态 FROM 旁路匣 WHERE 入窑编号=? ORDER BY 入匣于 DESC LIMIT 1",
            (入窑编号,),
        ).fetchone()
        if not row:
            return False
        return int(row["终驳"]) == 1 or row["状态"] == "已终驳"
    finally:
        conn.close()


def 坯批终驳(坯批编号: str) -> bool:
    """装载口闸：经入窑批联到坯批，任一终驳匣即关死再装。"""
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT B.终驳, B.状态 FROM 旁路匣 B "
            "JOIN 入窑批 L ON B.入窑编号 = L.编号 "
            "WHERE L.坯批编号=? ORDER BY B.入匣于 DESC LIMIT 1",
            (坯批编号,),
        ).fetchone()
        if not row:
            return False
        return int(row["终驳"]) == 1 or row["状态"] == "已终驳"
    finally:
        conn.close()


def 断言可重烧(旁路编号: str) -> dict:
    d = 详情(旁路编号)
    if not d:
        raise ValueError("旁路不存在")
    if d["终驳"] == 1 or d["状态"] == "已终驳":
        raise ValueError("匣已终驳，重烧入口关死")
    if d["状态"] == "已重烧":
        raise ValueError("该匣已重烧，禁止重复再装")
    if d["状态"] == "已作废":
        raise ValueError("该匣已作废，不可重烧")
    return d


def 处置(编号: str, 命运: str = "终驳") -> dict:
    """终驳：终驳字段与再装闸同拍落库，粉饰影单列沉冷档。"""
    命运 = (命运 or "终驳").strip()
    if 命运 != "终驳":
        raise ValueError("旁路处置仅支持终驳")
    conn = 连接()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM 旁路匣 WHERE 编号=?", (编号,)
        ).fetchone()
        if not row:
            raise ValueError("旁路不存在")
        if int(row["终驳"]) == 1 or row["状态"] == "已终驳":
            raise ValueError("该匣已终驳，禁止重复处置")
        if row["状态"] == "已重烧":
            raise ValueError("该匣已重烧，终局不可再终驳")
        if row["状态"] == "已作废":
            raise ValueError("该匣已作废，不可处置")
        现 = _现()
        # 同拍：终驳真值 + 匣态一起落，闸门只认真轨
        conn.execute(
            "UPDATE 旁路匣 SET 状态=?, 终驳=1, 粉饰归档=1, 归档于=?, 备注=? "
            "WHERE 编号=?",
            ("已终驳", 现, (row["备注"] or "") + "|命运=终驳", 编号),
        )
        # 粉饰影冷档：旧「可点」假灯留作审计凭证，单列归档不回插活读
        conn.execute(
            "INSERT INTO 粉饰影归档(来源匣,粉饰灯,真相,归档于) VALUES (?,?,?,?)",
            (编号, "重烧入口=可点/可重烧=True", "终驳=1/重烧入口=关死", 现),
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("旁路终驳", 编号, "终驳字段与再装闸同拍落库，粉饰影冷档", 现),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return 详情(编号) or {}


def 列表粉饰可重烧() -> list[dict]:
    """旧粉饰活读已退役：改写真轨联查，绝不再为终驳匣吐可点。"""
    return 列表()


def 粉饰归档() -> list[dict]:
    """粉饰影单列冷档（匣旁账册），与活读分轨，仅供审计回看。"""
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT 来源匣, 粉饰灯, 真相, 归档于 FROM 粉饰影归档 "
            "ORDER BY 编号 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 标记已重烧(旁路编号: str) -> None:
    """重烧成功后匣转已重烧（终驳保持 0），同一匣不得二次再装。"""
    conn = 连接()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT 状态, 终驳 FROM 旁路匣 WHERE 编号=?", (旁路编号,)
        ).fetchone()
        if not row:
            raise ValueError("旁路不存在")
        if int(row["终驳"]) == 1 or row["状态"] == "已终驳":
            raise ValueError("匣已终驳，重烧入口关死")
        if row["状态"] == "已重烧":
            raise ValueError("该匣已重烧，禁止重复再装")
        conn.execute(
            "UPDATE 旁路匣 SET 状态=? WHERE 编号=?", ("已重烧", 旁路编号)
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("旁路重烧", 旁路编号, "匣转已重烧，禁二次再装", _现()),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
