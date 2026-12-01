"""SQLite 连接与表结构。"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

数据目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
夹具目录 = Path(os.environ.get("夹具目录", Path(__file__).resolve().parent.parent.parent / "fixtures"))
库路径 = 数据目录 / "窑火.db"


def 连接() -> sqlite3.Connection:
    数据目录.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(库路径, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS 用户 (
  账号 TEXT PRIMARY KEY,
  密码 TEXT NOT NULL,
  显示名 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 会话 (
  令牌 TEXT PRIMARY KEY,
  账号 TEXT NOT NULL,
  过期于 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 坯批 (
  编号 TEXT PRIMARY KEY,
  釉系 TEXT NOT NULL,
  泥料 TEXT NOT NULL,
  件数 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 工艺曲线 (
  编号 TEXT PRIMARY KEY,
  名称 TEXT NOT NULL,
  峰值温度 INTEGER NOT NULL,
  保温分钟 INTEGER NOT NULL,
  升温斜率 REAL NOT NULL,
  最低硬度 REAL NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 入窑批 (
  编号 TEXT PRIMARY KEY,
  坯批编号 TEXT NOT NULL,
  工艺编号 TEXT NOT NULL,
  窑位 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  实测峰值 INTEGER NOT NULL DEFAULT 0,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (坯批编号) REFERENCES 坯批(编号),
  FOREIGN KEY (工艺编号) REFERENCES 工艺曲线(编号)
);
CREATE TABLE IF NOT EXISTS 旁路匣 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  原因 TEXT NOT NULL,
  入匣于 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  终驳 INTEGER NOT NULL DEFAULT 0,
  粉饰归档 INTEGER NOT NULL DEFAULT 0,
  归档于 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
CREATE TABLE IF NOT EXISTS 粉饰影归档 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  来源匣 TEXT NOT NULL,
  粉饰灯 TEXT NOT NULL,
  真相 TEXT NOT NULL,
  归档于 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 出窑检 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  硬度 REAL NOT NULL,
  色差 REAL NOT NULL,
  结论 TEXT NOT NULL,
  检于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
CREATE TABLE IF NOT EXISTS 窑规 (
  键 TEXT PRIMARY KEY,
  值 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 操作痕 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  动作 TEXT NOT NULL,
  对象 TEXT NOT NULL,
  详情 TEXT NOT NULL,
  发生于 TEXT NOT NULL
);
"""


def 初始化库() -> None:
    conn = 连接()
    try:
        conn.executescript(SCHEMA)
        # 旧库迁移：CREATE IF NOT EXISTS 不会给已存在的旁路匣补列
        现有列 = {r[1] for r in conn.execute("PRAGMA table_info(旁路匣)").fetchall()}
        if "终驳" not in 现有列:
            conn.execute("ALTER TABLE 旁路匣 ADD COLUMN 终驳 INTEGER NOT NULL DEFAULT 0")
        if "粉饰归档" not in 现有列:
            conn.execute("ALTER TABLE 旁路匣 ADD COLUMN 粉饰归档 INTEGER NOT NULL DEFAULT 0")
        if "归档于" not in 现有列:
            conn.execute("ALTER TABLE 旁路匣 ADD COLUMN 归档于 TEXT NOT NULL DEFAULT ''")
        # 迁移前已被写成「已终驳」的历史行，补真终驳值，杜绝带假绿入库
        conn.execute(
            "UPDATE 旁路匣 SET 终驳=1 WHERE 状态='已终驳' AND 终驳=0"
        )
        conn.commit()
    finally:
        conn.close()
