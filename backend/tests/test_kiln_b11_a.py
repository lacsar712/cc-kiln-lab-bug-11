"""窑火失败测甲（骨签 kiln-bug-11-重烧粉饰）。

夹具键：色差旁路 → 入匣 → 终驳 → 再装载。
终驳匣号后重烧入口必须关死：真重烧口拒、静默改状态直装同样拒、
回执不得再粉饰可点；未终驳匣仍可正常重烧，闸只认真终驳。
"""
from __future__ import annotations

import pytest

from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 夹具 as 夹具服
from app.services import 坯批 as 坯批服
from app.services import 旁路 as 旁路服


def _色差匣() -> dict:
    s = 夹具服.造色差旁路()
    return {"匣": s["旁路"]["编号"], "入窑": s["入窑"]["编号"], "坯": s["入窑"]["坯批编号"],
            "工艺": s["入窑"]["工艺编号"]}


def test_甲1_终驳后真重烧口关死():
    确保种子()
    k = _色差匣()
    旁路服.处置(k["匣"], "终驳")

    with pytest.raises(ValueError, match="终驳|关死"):
        入窑服.重烧(k["匣"], {"编号": "IN-RB-A1", "窑位": "窑位-重烧甲"})


def test_甲2_终驳后改状态静默直装仍须拒():
    确保种子()
    k = _色差匣()
    旁路服.处置(k["匣"], "终驳")
    # 静默洞：绕过页面按钮，直接把坯批拨回待装再装
    坯批服.改状态(k["坯"], "待装")
    with pytest.raises(ValueError, match="终驳|关死"):
        入窑服.装载(
            {
                "编号": "IN-RB-A2",
                "坯批编号": k["坯"],
                "工艺编号": k["工艺"],
                "窑位": "窑位-重烧乙",
                "实测峰值": 1281,
            }
        )


def test_甲3_终驳回执与详情不得粉饰():
    确保种子()
    k = _色差匣()
    回执 = 旁路服.处置(k["匣"], "终驳")
    assert 回执["状态"] == "已终驳"
    assert 回执["终驳"] == 1
    assert 回执["可重烧"] is False
    assert 回执["重烧入口"] == "关死"
    assert 回执.get("_粉饰") is not True

    d = 旁路服.详情(k["匣"])
    assert d["终驳"] == 1
    assert d["可重烧"] is False
    assert d["重烧入口"] == "关死"


def test_甲4_未终驳匣仍可重烧且不可双重烧():
    确保种子()
    k = _色差匣()  # 仅入匣、待处置，未终驳
    out = 入窑服.重烧(k["匣"], {"编号": "IN-RB-A4", "窑位": "窑位-重烧丙"})
    assert out["状态"] == "在窑"
    旧匣 = 旁路服.详情(k["匣"])
    assert 旧匣["状态"] == "已重烧"
    assert 旧匣["终驳"] == 0
    # 同一匣第二次重烧必须拒，防双装
    with pytest.raises(ValueError):
        入窑服.重烧(k["匣"], {"编号": "IN-RB-A4X", "窑位": "窑位-重烧丁"})


def test_甲5_已重烧匣终局不可再终驳():
    确保种子()
    k = _色差匣()
    入窑服.重烧(k["匣"], {"编号": "IN-RB-A5", "窑位": "窑位-重烧戊"})
    # 重烧成功即终局，不得再被终驳盖回假绿
    with pytest.raises(ValueError, match="已重烧"):
        旁路服.处置(k["匣"], "终驳")
    匣 = 旁路服.详情(k["匣"])
    assert 匣["状态"] == "已重烧"
    assert 匣["终驳"] == 0
    assert 匣["可重烧"] is False
