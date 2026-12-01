"""窑火失败测乙（骨签 kiln-bug-11-重烧粉饰）。

列表/卡片/详情不得把可重烧粉饰误标成终驳绿：
活读走真终驳集（匣旁联查），旧的粉饰集合不得顶替终驳真值；
粉饰影须单列冷档归档，不与活读同列混读。
"""
from __future__ import annotations

from app.seed import 确保种子
from app.services import 夹具 as 夹具服
from app.services import 旁路 as 旁路服


def _两匣() -> tuple[dict, dict]:
    s1 = 夹具服.造色差旁路()
    return s1["旁路"], s1["入窑"]


def test_乙1_终驳匣在列表中读真终驳且不可重烧():
    确保种子()
    匣, _入窑 = _两匣()
    旁路服.处置(匣["编号"], "终驳")

    行 = next(r for r in 旁路服.列表() if r["编号"] == 匣["编号"])
    assert 行["状态"] == "已终驳"
    assert 行["终驳"] == 1
    assert 行["可重烧"] is False
    assert 行["重烧入口"] == "关死"
    assert 行.get("_粉饰") is not True


def test_乙2_粉饰活读函数已退役不回假绿():
    确保种子()
    匣, _入窑 = _两匣()
    旁路服.处置(匣["编号"], "终驳")
    # 旧粉饰入口若仍存在，也不得再为终驳匣吐出可点
    rows = 旁路服.列表粉饰可重烧()
    行 = next(r for r in rows if r["编号"] == 匣["编号"])
    assert 行.get("可重烧") is not True
    assert 行.get("重烧入口") != "可点"
    assert 行.get("_粉饰") is not True


def test_乙3_粉饰影单列冷档不与活读混列():
    确保种子()
    匣, _入窑 = _两匣()
    旁路服.处置(匣["编号"], "终驳")

    活 = {r["编号"]: r for r in 旁路服.列表()}
    档 = 旁路服.粉饰归档()
    assert isinstance(档, list)
    # 冷档单列：每行就是一条粉饰影凭证，绝不回插活读列表
    活键 = set(活)
    for 影 in 档:
        assert 影["来源匣"] in 活键
        assert "可重烧" not in 活[影["来源匣"]] or 活[影["来源匣"]]["可重烧"] is False
    # 终驳匣的粉饰影必须可在冷档查到（可验粉饰影）
    assert any(影["来源匣"] == 匣["编号"] for 影 in 档)


def test_乙4_看板面板读真轨不再假绿():
    确保种子()
    匣, _入窑 = _两匣()
    旁路服.处置(匣["编号"], "终驳")

    from app.services import rejpaint

    d = rejpaint.dashboard()
    assert d["aligned"] is True
    assert d["truth"] != "粉饰可点"
    assert d["active_read"] == "true_track"
    assert d["panel_pack_mismatch"] is False
