# -*- coding: utf-8 -*-
"""商品收藏与用户浏览记录服务。"""
from app.core.exceptions import NotFoundException
from app.db import database as db

BROWSE_KEEP = 30  # 每用户保留最近浏览条数


def is_favorited(user_id, goods_id):
    if not user_id or not goods_id:
        return False
    return bool(db.query_one(
        "SELECT id FROM user_favorite WHERE user_id=? AND goods_id=?", (user_id, goods_id)))


def toggle_favorite(user_id, goods_id):
    g = db.query_one("SELECT id FROM goods WHERE id=? AND is_deleted=0", (goods_id,))
    if not g:
        raise NotFoundException("商品不存在")
    if is_favorited(user_id, goods_id):
        db.execute("DELETE FROM user_favorite WHERE user_id=? AND goods_id=?", (user_id, goods_id))
        return {"favorited": False}
    db.execute("INSERT OR IGNORE INTO user_favorite(user_id, goods_id) VALUES(?,?)",
               (user_id, goods_id))
    return {"favorited": True}


def list_favorites(user_id, page=1, page_size=50):
    total = db.query_one("SELECT COUNT(*) AS c FROM user_favorite WHERE user_id=?", (user_id,))["c"]
    rows = db.query_all(
        "SELECT g.id, g.title, g.price, g.condition_desc, g.status, g.view_count,"
        " (SELECT file_path FROM goods_attachment a WHERE a.goods_id=g.id AND a.attach_type=0"
        "  AND a.is_deleted=0 ORDER BY a.id LIMIT 1) AS cover"
        " FROM user_favorite f JOIN goods g ON g.id=f.goods_id"
        " WHERE f.user_id=? AND g.is_deleted=0 ORDER BY f.id DESC LIMIT ? OFFSET ?",
        (user_id, page_size, (page - 1) * page_size))
    return total, rows


def record_browse(user_id, goods_id):
    """记录一次浏览（同一用户同一商品只保留最新一条）。"""
    if not user_id or not goods_id:
        return
    db.execute("DELETE FROM user_browse_log WHERE user_id=? AND goods_id=?", (user_id, goods_id))
    db.execute("INSERT INTO user_browse_log(user_id, goods_id) VALUES(?,?)", (user_id, goods_id))
    db.execute(
        "DELETE FROM user_browse_log WHERE user_id=? AND id NOT IN"
        " (SELECT id FROM user_browse_log WHERE user_id=? ORDER BY id DESC LIMIT ?)",
        (user_id, user_id, BROWSE_KEEP))


def interest_categories(user_id, limit=5):
    """根据收藏 + 浏览记录返回用户感兴趣的类目 id（去重保序）。"""
    ids = []
    for sql in (
        "SELECT DISTINCT g.category_id AS cid FROM user_favorite f JOIN goods g ON g.id=f.goods_id"
        " WHERE f.user_id=? ORDER BY f.id DESC LIMIT ?",
        "SELECT DISTINCT g.category_id AS cid FROM user_browse_log b JOIN goods g ON g.id=b.goods_id"
        " WHERE b.user_id=? ORDER BY b.id DESC LIMIT ?",
    ):
        rows = db.query_all(sql, (user_id, limit))
        ids += [r["cid"] for r in rows]
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out[:limit]
