# -*- coding: utf-8 -*-
"""系统版本管理服务（演示用：列表 / 回退 / 模拟更新）。"""
import re

from app.core.exceptions import BizException
from app.db import database as db


def list_versions():
    rows = db.query_all("SELECT * FROM app_version ORDER BY id DESC")
    current = db.query_one("SELECT version FROM app_version WHERE is_current=1")
    return {"current": (current or {}).get("version", ""), "list": rows}


def rollback(version):
    if not db.query_one("SELECT id FROM app_version WHERE version=?", (version,)):
        raise BizException("版本不存在", 400)
    db.execute("UPDATE app_version SET is_current=0")
    db.execute("UPDATE app_version SET is_current=1 WHERE version=?", (version,))
    return list_versions()


def update_version():
    current = db.query_one("SELECT version FROM app_version WHERE is_current=1")
    new_ver = _bump((current or {}).get("version", "v1.0.0"))
    db.execute("UPDATE app_version SET is_current=0")
    db.execute("INSERT INTO app_version(version, note, is_current) VALUES(?,?,?)",
               (new_ver, "模拟更新到最新版本", 1))
    return list_versions()


def _bump(ver):
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", ver or "")
    if m:
        return "v%s.%s.%d" % (m.group(1), m.group(2), int(m.group(3)) + 1)
    return (ver or "v1.0.0") + ".1"
