# -*- coding: utf-8 -*-
"""用户 AI 配额服务。"""
from app.core.exceptions import QuotaException
from app.db import database as db


def get_quota(user_id):
    row = db.query_one("SELECT gen_content_count, estimate_count FROM user_quota WHERE user_id=?",
                       (user_id,))
    if not row:
        db.execute("INSERT INTO user_quota(user_id, gen_content_count, estimate_count) VALUES(?,?,?)",
                   (user_id, 0, 0))
        row = {"gen_content_count": 0, "estimate_count": 0}
    return row


def check_and_consume(user_id, ai_type):
    """校验并扣减配额；耗尽抛 QuotaException（仅阻断 AI 增值，不影响基础业务）。"""
    col = "gen_content_count" if ai_type == "gen_content" else "estimate_count"
    row = get_quota(user_id)
    remain = int(row[col] or 0)
    if remain <= 0:
        raise QuotaException()
    db.execute("UPDATE user_quota SET %s=%s-1, update_time=datetime('now','localtime') WHERE user_id=?"
               % (col, col), (user_id,))
    return remain - 1


def reset_quota(user_id, gen=None, estimate=None):
    """管理员重置配额。"""
    if gen is not None:
        db.execute("UPDATE user_quota SET gen_content_count=? WHERE user_id=?", (gen, user_id))
    if estimate is not None:
        db.execute("UPDATE user_quota SET estimate_count=? WHERE user_id=?", (estimate, user_id))
    return get_quota(user_id)
