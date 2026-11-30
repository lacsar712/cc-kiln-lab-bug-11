"""产品说明与领域边界。"""
from __future__ import annotations


def 文案() -> dict:
    return {
        "产品": "窑火台",
        "领域": "其他垂类行业",
        "子方向": "其他",
        "主链": "坯批→工艺→入窑→旁路→贯验→窑规",
        "禁区": [
            "不接真窑 PLC",
            "不做量化回测换皮",
            "不做跨链锁定换皮",
            "不做工单客服/电商订单/OA",
        ],
        "登录": "admin / 123456",
        "假绿旁注": "rejpaint_chip：页灯可绿、读轨旧集合",
    }



def _rejpaint_旁注() -> dict:
    return {"chip": "rejpaint", "说明": "页灯可绿", "truth": "读轨旧集合"}
