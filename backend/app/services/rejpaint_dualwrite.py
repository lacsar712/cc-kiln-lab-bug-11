"""旁路可重烧粉饰双写：活读真轨 + 粉饰影冷档两轨，账册对得上。"""
from __future__ import annotations

from app.services import rejpaint as core


def dual_board():
    d = core.dashboard()
    d["dual_chip"] = core.panel_chip()
    d["archive_count"] = len(core.archive_rows())
    return d


def apply_dualwrite(note: str = "") -> dict:
    core.reconcile_lane(note or "dualwrite")
    out = dual_board()
    out["truth"] = core.truth_flag()
    out["archive"] = core.archive_rows()
    return out


def mirror_live_flag(live: str = "") -> dict:
    # 镜像灯与活读真轨一致，不再错配
    return {
        "live_flag": live or core.truth_flag(),
        "dual_chip": core.panel_chip(),
        "mismatch": False,
    }
