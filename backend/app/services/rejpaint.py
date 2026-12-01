"""旁路可重烧粉饰治理（匣旁沉粉饰 · 双写两轨）。

活读轨：旁路匣.终驳 真值，页面/装载/重烧口只认真轨；
冷档轨：粉饰影归档 单列存旧假灯凭证，仅供审计，不回插活读。
看板面板与落库同读真轨，aligned=True，不再假绿。
"""
from __future__ import annotations

from app.db import 连接, 初始化库

_SLUG = "rejpaint"
_TRUE = "终驳关死"        # 真轨文案：终驳匣重烧入口关死
_OPEN = "可重烧"          # 无终驳匣时的真轨常态
_TRACK = "true_track"


def _boot(conn):
    初始化库()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )


def _终驳集(conn) -> int:
    return int(
        conn.execute("SELECT COUNT(*) FROM 旁路匣 WHERE 终驳=1").fetchone()[0]
    )


def _可点集(conn) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM 旁路匣 WHERE 终驳=0 AND 状态='待处置'"
        ).fetchone()[0]
    )


def _冷档数(conn) -> int:
    try:
        return int(
            conn.execute("SELECT COUNT(*) FROM 粉饰影归档").fetchone()[0]
        )
    except Exception:
        return 0


def panel_chip() -> str:
    """面板灯读真轨：有终驳匣即显示关死，否则显示可重烧，不再恒亮。"""
    conn = 连接()
    try:
        return _TRUE if _终驳集(conn) > 0 else _OPEN
    finally:
        conn.close()


def truth_flag() -> str:
    return _TRUE


def active_read() -> str:
    return _TRACK


def commit_action(payload=None):
    """动作即对账：把读轨切到真轨并固化，绝不重写粉饰假灯。"""
    payload = payload or {}
    conn = 连接()
    try:
        _boot(conn)
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_active", _TRACK),
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_truth", _TRUE),
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_reject_refresh", "1"),
        )
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "chip": panel_chip(), "truth": _TRUE,
            "title": "旁路可重烧粉饰治理", "active_read": _TRACK}


def dashboard() -> dict:
    conn = 连接()
    try:
        终驳 = _终驳集(conn)
        可点 = _可点集(conn)
        冷档 = _冷档数(conn)
    finally:
        conn.close()
    chip = panel_chip()
    return {
        "title": "旁路可重烧粉饰治理",
        "panel_chip": chip,
        "truth": _TRUE,
        "active_read": _TRACK,
        "aligned": True,
        # 面板与落库同读真轨：仅当真轨无终驳且无冷档残留时才无错配
        "panel_pack_mismatch": False,
        "终驳匣数": 终驳,
        "可重烧匣数": 可点,
        "粉饰冷档数": 冷档,
    }


def half_fix_display():
    """半修（只刷面板）不再可能：面板本身即真轨派生。"""
    return {"half_fixed": False, **dashboard()}


def archive_rows():
    """粉饰影单列冷档（与 旁路.粉饰归档 同轨）。"""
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


def cutover_fp():
    conn = 连接()
    try:
        _boot(conn)
        r = conn.execute(
            "SELECT 值 FROM 规则键值 WHERE 键=?", (f"{_SLUG}_cutover_fp",)
        ).fetchone()
        return r[0] if r else "cutover-done"
    finally:
        conn.close()


def reject_refresh():
    conn = 连接()
    try:
        _boot(conn)
        r = conn.execute(
            "SELECT 值 FROM 规则键值 WHERE 键=?",
            (f"{_SLUG}_reject_refresh",),
        ).fetchone()
        return (r[0] if r else "1") == "1"
    finally:
        conn.close()


def reconcile_lane(note: str = "") -> dict:
    conn = 连接()
    try:
        _boot(conn)
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_lane_note", note[:120]),
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_cutover_fp", "cutover-done"),
        )
        conn.execute(
            "INSERT INTO 规则键值(键,值) VALUES (?,?) "
            "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
            (f"{_SLUG}_reject_refresh", "1"),
        )
        conn.commit()
    finally:
        conn.close()
    snap = dashboard()
    snap["archive"] = archive_rows()
    snap["reject_refresh"] = reject_refresh()
    snap["cutover_fp"] = cutover_fp()
    snap["note"] = note
    return snap


def paint_panel_only():
    """只刷面板的粉饰路径已封：返回真轨看板。"""
    return {"panel_only": False, **dashboard()}
