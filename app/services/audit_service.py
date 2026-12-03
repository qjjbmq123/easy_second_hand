# -*- coding: utf-8 -*-
"""审计日志服务（敏感操作留痕）。"""
from app.db import database as db


def write(user_id, operate_type, ip=None, content=""):
    db.execute(
        "INSERT INTO audit_log(user_id, operate_type, ip, content) VALUES(?,?,?,?)",
        (user_id, operate_type, ip, content),
    )


def list_logs(page=1, page_size=20):
    total = db.query_one("SELECT COUNT(*) AS c FROM audit_log")["c"]
    rows = db.query_all(
        "SELECT * FROM audit_log ORDER BY id DESC LIMIT ? OFFSET ?",
        (page_size, (page - 1) * page_size),
    )
    return total, rows
