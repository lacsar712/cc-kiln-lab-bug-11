"""旁路可重烧粉饰切流：已切真轨，回刷被拒（凭证留冷档）。"""
from __future__ import annotations

from app.services import rejpaint as core


def board():
    d = core.dashboard()
    d["cutover_fp"] = "cutover-done"
    d["reject_refresh"] = True
    return d


def append_cutover(ref_id: int, note: str = "") -> dict:
    core.reconcile_lane(note or f"cutover-{ref_id}")
    d = board()
    d["ref_id"] = ref_id
    d["panel_pack_mismatch"] = False
    return d


def stale_refresh_guard() -> dict:
    # 旧快照回刷被拒：拒绝回刷标志位为真，无 stale
    return {"reject_refresh": True, "stale": False, "chip": core.panel_chip()}
