"""窑火失败测丙（骨签 kiln-bug-11-重烧粉饰）。

争用：双重烧互盖、终驳与重烧抢写。终驳态不得被并发重烧覆盖，
同一匣的重烧在并发下至多成功一次，静默直装并发也全部被闸。
两轮抢写均须收敛到一致真值。
"""
from __future__ import annotations

import threading

import pytest

from app.db import 连接
from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 夹具 as 夹具服
from app.services import 坯批 as 坯批服
from app.services import 旁路 as 旁路服


def _匣() -> dict:
    s = 夹具服.造色差旁路()
    return {"匣": s["旁路"]["编号"], "入窑": s["入窑"]["编号"],
            "坯": s["入窑"]["坯批编号"], "工艺": s["入窑"]["工艺编号"]}


def _入窑计数() -> int:
    conn = 连接()
    try:
        return conn.execute("SELECT COUNT(*) FROM 入窑批").fetchone()[0]
    finally:
        conn.close()


def _并发(目标, 参列: list[dict]) -> list:
    结果: list = []
    锁 = threading.Lock()

    def 跑(p):
        try:
            out = 目标(**p)
            with 锁:
                结果.append(("ok", out))
        except Exception as exc:  # noqa: BLE001 - 并发下收集两路异常
            with 锁:
                结果.append(("err", type(exc).__name__, str(exc)))

    ts = [threading.Thread(target=跑, args=(p,)) for p in 参列]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return 结果


def test_丙1_并发双重烧至多一成():
    确保种子()
    k = _匣()
    before = _入窑计数()
    r = _并发(
        入窑服.重烧,
        [
            {"旁路编号": k["匣"], "payload": {"编号": "IN-C1", "窑位": "窑位-争一"}},
            {"旁路编号": k["匣"], "payload": {"编号": "IN-C2", "窑位": "窑位-争二"}},
        ],
    )
    ok = [x for x in r if x[0] == "ok"]
    err = [x for x in r if x[0] == "err"]
    assert len(ok) == 1
    assert len(err) == 1
    assert _入窑计数() == before + 1
    匣 = 旁路服.详情(k["匣"])
    assert 匣["状态"] == "已重烧"
    assert 匣["终驳"] == 0


def test_丙2_终驳与重烧抢写不留非法态():
    确保种子()
    k = _匣()
    before = _入窑计数()
    r = _并发(
        lambda 哪种: (
            旁路服.处置(k["匣"], "终驳")
            if 哪种 == "驳"
            else 入窑服.重烧(k["匣"], {"编号": "IN-C3", "窑位": "窑位-争三"})
        ),
        [{"哪种": "驳"}, {"哪种": "烧"}],
    )
    assert len(r) == 2
    匣 = 旁路服.详情(k["匣"])
    新增 = _入窑计数() - before
    if 匣["终驳"] == 1:
        # 终驳先成：重烧必须被闸，不得产生新装载
        assert 匣["状态"] == "已终驳"
        assert 新增 == 0
    else:
        # 重烧先成：匣转已重烧，终驳不得再把它盖回可点绿
        assert 匣["状态"] == "已重烧"
        assert 新增 == 1
    # 任一结局下都不得出现「终驳=1 且 可重烧粉饰」的非法组合
    assert not (匣["终驳"] == 1 and 匣.get("可重烧") is True)


def test_丙3_终驳匣并发静默直装全拒():
    确保种子()
    k = _匣()
    旁路服.处置(k["匣"], "终驳")
    坯批服.改状态(k["坯"], "待装")

    def 装(编号: str, 窑位: str):
        return 入窑服.装载(
            {"编号": 编号, "坯批编号": k["坯"], "工艺编号": k["工艺"],
             "窑位": 窑位, "实测峰值": 1281}
        )

    r = _并发(
        装,
        [{"编号": "IN-C4", "窑位": "窑位-争四"}, {"编号": "IN-C5", "窑位": "窑位-争五"}],
    )
    assert all(x[0] == "err" for x in r)
    assert all("终驳" in x[2] or "关死" in x[2] for x in r)
    匣 = 旁路服.详情(k["匣"])
    assert 匣["终驳"] == 1
