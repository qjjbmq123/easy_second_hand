# -*- coding: utf-8 -*-
"""商品类目与商品管理服务：草稿/发布/预审/审核/检索/收藏/推荐。"""
import json

from app.core import security
from app.core.exceptions import BizException, NotFoundException
from app.core.response import paged
from app.db import database as db
from app.models.constants import (
    AttachParseStatus, AttachType, GoodsStatus, SourceType, UserRole,
)
from app.services import audit_service, kb_service
from app.utils import file_helper


def _parse_price(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _serialize(g, include_risk=False):
    return {
        "id": g["id"], "user_id": g["user_id"], "category_id": g["category_id"],
        "title": g["title"], "price": g["price"], "condition_desc": g["condition_desc"],
        "trade_type": g["trade_type"], "description": g["description"], "status": g["status"],
        "ai_risk_tag": g["ai_risk_tag"] if include_risk else "",
        "audit_reject_reason": g.get("audit_reject_reason"),
        "view_count": g.get("view_count") or 0,
        "brand": g.get("brand") or "",
        "model": g.get("model") or "",
        "free_shipping": g.get("free_shipping") or 0,
        "condition_level": g.get("condition_level") or 0,
        "create_time": g["create_time"],
    }


def _parse_params(params_json):
    try:
        return json.loads(params_json or "[]")
    except Exception:
        return []


def _cover(goods_id):
    a = db.query_one(
        "SELECT file_path FROM goods_attachment WHERE goods_id=? AND attach_type=? AND is_deleted=0"
        " ORDER BY id LIMIT 1",
        (goods_id, AttachType.IMAGE))
    return a["file_path"] if a else "/static/img/avatar.svg"


def _with_cover(g):
    d = _serialize(g)
    d["cover"] = _cover(g["id"])
    seller = db.query_one("SELECT nickname, avatar FROM user WHERE id=?", (g["user_id"],))
    d["seller_nickname"] = (seller or {}).get("nickname") or ""
    d["seller_avatar"] = (seller or {}).get("avatar") or ""
    return d


def _save_files(goods_id, images, pdfs):
    for f in (images or []):
        path = file_helper.save_image(f)
        db.execute(
            "INSERT INTO goods_attachment(goods_id, attach_type, file_path, parse_status) VALUES(?,?,?,?)",
            (goods_id, AttachType.IMAGE, path, AttachParseStatus.SUCCESS),
        )
    for f in (pdfs or []):
        path = file_helper.save_pdf(f)
        db.execute(
            "INSERT INTO goods_attachment(goods_id, attach_type, file_path, parse_status) VALUES(?,?,?,?)",
            (goods_id, AttachType.OTHER_PDF, path, AttachParseStatus.PENDING),
        )


def save_draft(user_id, fields, images, pdfs):
    """保存草稿：不触发解析与预审。"""
    category_id = int(fields.get("category_id") or 0)
    if category_id <= 0:
        raise BizException("请选择商品类目", 400)
    gid = db.execute(
        "INSERT INTO goods(user_id, category_id, title, price, condition_desc, trade_type,"
        " description, brand, model, free_shipping, condition_level, status)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (user_id, category_id, fields.get("title") or "", _parse_price(fields.get("price")),
         fields.get("condition_desc") or "", int(fields.get("trade_type") or 0),
         fields.get("description") or "", fields.get("brand") or "", fields.get("model") or "",
         int(fields.get("free_shipping") or 0), int(fields.get("condition_level") or 0),
         GoodsStatus.DRAFT),
    )
    _save_files(gid, images, pdfs)
    return {"goods_id": gid}


def update_draft(user_id, goods_id, fields, images, pdfs):
    """保存已有草稿：仅 DRAFT 状态可编辑，不触发解析与预审。"""
    g = db.query_one("SELECT * FROM goods WHERE id=? AND user_id=? AND is_deleted=0",
                     (goods_id, user_id))
    if not g:
        raise NotFoundException("商品不存在")
    if g["status"] != GoodsStatus.DRAFT:
        raise BizException("仅草稿状态可编辑；已上架商品请先下架", 400)
    category_id = int(fields.get("category_id") or g["category_id"])
    if category_id <= 0:
        raise BizException("请选择商品类目", 400)
    db.execute(
        "UPDATE goods SET category_id=?, title=?, price=?, condition_desc=?, trade_type=?,"
        " description=?, brand=?, model=?, free_shipping=?, condition_level=?,"
        " update_time=datetime('now','localtime') WHERE id=?",
        (category_id,
         fields.get("title") if fields.get("title") is not None else g["title"],
         _parse_price(fields.get("price")) or g["price"],
         fields.get("condition_desc") if fields.get("condition_desc") is not None else g["condition_desc"],
         int(fields.get("trade_type")) if fields.get("trade_type") is not None else g["trade_type"],
         fields.get("description") if fields.get("description") is not None else g["description"],
         fields.get("brand") if fields.get("brand") is not None else g.get("brand") or "",
         fields.get("model") if fields.get("model") is not None else g.get("model") or "",
         int(fields.get("free_shipping")) if fields.get("free_shipping") is not None else g.get("free_shipping") or 0,
         int(fields.get("condition_level")) if fields.get("condition_level") is not None else g.get("condition_level") or 0,
         goods_id),
    )
    _save_files(goods_id, images, pdfs)
    return {"goods_id": goods_id}


def submit_goods(user_id, goods_id, fields, images, pdfs):
    """提交发布：草稿 -> 待 AI 预审，触发后台解析与预审。"""
    g = db.query_one("SELECT * FROM goods WHERE id=? AND user_id=? AND is_deleted=0",
                     (goods_id, user_id))
    if not g:
        raise NotFoundException("商品不存在")
    price = _parse_price(fields.get("price"))
    if price <= 0:
        raise BizException("请输入有效价格", 400)
    db.execute(
        "UPDATE goods SET category_id=?, title=?, price=?, condition_desc=?, trade_type=?,"
        " description=?, brand=?, model=?, free_shipping=?, condition_level=?,"
        " status=?, ai_risk_tag='', audit_reject_reason=NULL,"
        " update_time=datetime('now','localtime') WHERE id=?",
        (int(fields.get("category_id") or g["category_id"]),
         fields.get("title") if fields.get("title") is not None else g["title"],
         price,
         fields.get("condition_desc") if fields.get("condition_desc") is not None else g["condition_desc"],
         int(fields.get("trade_type") or g["trade_type"]),
         fields.get("description") if fields.get("description") is not None else g["description"],
         fields.get("brand") if fields.get("brand") is not None else g.get("brand") or "",
         fields.get("model") if fields.get("model") is not None else g.get("model") or "",
         int(fields.get("free_shipping")) if fields.get("free_shipping") is not None else g.get("free_shipping") or 0,
         int(fields.get("condition_level")) if fields.get("condition_level") is not None else g.get("condition_level") or 0,
         GoodsStatus.WAIT_PRE_AUDIT, goods_id),
    )
    _save_files(goods_id, images, pdfs)
    return {"goods_id": goods_id, "status": GoodsStatus.WAIT_PRE_AUDIT, "msg": "已提交发布，等待审核"}


def background_parse_and_preaudit(goods_id):
    """后台任务：解析 PDF -> 切片入库 -> 重建索引 -> AI 预审 -> 待人工审核。"""
    pdfs = db.query_all(
        "SELECT * FROM goods_attachment WHERE goods_id=? AND is_deleted=0 AND attach_type!=?",
        (goods_id, AttachType.IMAGE),
    )
    parse_texts = []
    for att in pdfs:
        try:
            db.execute("UPDATE goods_attachment SET parse_status=? WHERE id=?",
                       (AttachParseStatus.RUNNING, att["id"]))
            text = kb_service.parse_pdf(att["file_path"])
            db.execute("UPDATE goods_attachment SET parse_status=?, parse_result_json=? WHERE id=?",
                       (AttachParseStatus.SUCCESS, json.dumps({"text": text}, ensure_ascii=False), att["id"]))
            kb_service.add_slices(SourceType.GOODS_ATTACH, att["id"], None, text)
            parse_texts.append(text)
        except Exception as e:
            db.execute("UPDATE goods_attachment SET parse_status=?, parse_result_json=? WHERE id=?",
                       (AttachParseStatus.FAILED, json.dumps({"error": str(e)}, ensure_ascii=False), att["id"]))
    if pdfs:
        kb_service.persist_index()
    g = db.query_one("SELECT * FROM goods WHERE id=?", (goods_id,))
    if not g:
        return
    combined = " ".join([g["title"] or "", g["description"] or ""] + parse_texts)
    hits = security.detect_forbidden(combined)
    risk_tag = ",".join(hits)
    db.execute("UPDATE goods SET ai_risk_tag=?, status=?, update_time=datetime('now','localtime') WHERE id=?",
               (risk_tag, GoodsStatus.WAIT_MANUAL_AUDIT, goods_id))


def search_goods_ids(keyword, top=20):
    """关键词 -> 向量召回 + SQL LIKE 兜底 -> 商品 ID 列表（去重保序）。"""
    ids = []
    try:
        slices = kb_service.search(keyword, top_k=top, source_type=SourceType.GOODS_ATTACH)
        att_ids = list({s["source_id"] for s in slices})
        if att_ids:
            rows = db.query_all(
                "SELECT DISTINCT goods_id FROM goods_attachment WHERE id IN (%s)"
                % ",".join("?" * len(att_ids)), tuple(att_ids))
            ids += [r["goods_id"] for r in rows]
    except Exception:
        pass
    like_rows = db.query_all(
        "SELECT id FROM goods WHERE is_deleted=0 AND (title LIKE ? OR description LIKE ? OR brand LIKE ? OR model LIKE ?) LIMIT ?",
        ("%" + keyword + "%", "%" + keyword + "%", "%" + keyword + "%", "%" + keyword + "%", top))
    ids += [r["id"] for r in like_rows]
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out[:top]


def _category_with_children(category_id):
    """类目 id + 其子类目 id（一级类目筛选时把子类一起纳入）。"""
    ids = [int(category_id)]
    children = db.query_all(
        "SELECT id FROM category WHERE parent_id=? AND is_deleted=0", (int(category_id),))
    ids += [c["id"] for c in children]
    return ids


def list_goods(category_id=None, keyword=None, min_price=None, max_price=None,
               free_shipping=None, condition_level=None, sort=None, page=1, page_size=10):
    """C 端公开列表，仅已上架；支持筛选与排序。"""
    where = ["status=? AND is_deleted=0"]
    params = [GoodsStatus.ON_SHELF]
    if category_id:
        cids = _category_with_children(int(category_id))
        where.append("category_id IN (%s)" % ",".join("?" * len(cids)))
        params += cids
    if min_price is not None:
        where.append("price>=?")
        params.append(float(min_price))
    if max_price is not None:
        where.append("price<=?")
        params.append(float(max_price))
    if free_shipping is not None:
        where.append("free_shipping=?")
        params.append(int(free_shipping))
    if condition_level is not None:
        where.append("condition_level=?")
        params.append(int(condition_level))
    if keyword:
        ids = search_goods_ids(keyword)
        if not ids:
            return paged(0, page, page_size, [])
        where.append("id IN (%s)" % ",".join("?" * len(ids)))
        params += ids
    # 版本功能开关：商户功能关闭时，不展示认证商户的商品
    try:
        from app.services import version_service
        if not version_service.is_feature_active("merchant"):
            where.append("user_id NOT IN (SELECT id FROM user WHERE merchant_status=2)")
    except Exception:
        pass
    where_sql = " AND ".join(where)
    order_sql = {
        "newest": "id DESC",
        "price_asc": "price ASC, id DESC",
        "price_desc": "price DESC, id DESC",
        "views": "COALESCE(view_count,0) DESC, id DESC",
    }.get(sort, "id DESC")
    total = db.query_one("SELECT COUNT(*) AS c FROM goods WHERE " + where_sql, tuple(params))["c"]
    rows = db.query_all(
        "SELECT * FROM goods WHERE " + where_sql + " ORDER BY " + order_sql + " LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    return paged(total, page, page_size, [_with_cover(g) for g in rows])


def my_goods(user_id, page=1, page_size=10):
    total = db.query_one("SELECT COUNT(*) AS c FROM goods WHERE user_id=? AND is_deleted=0", (user_id,))["c"]
    rows = db.query_all(
        "SELECT * FROM goods WHERE user_id=? AND is_deleted=0 ORDER BY id DESC LIMIT ? OFFSET ?",
        (user_id, page_size, (page - 1) * page_size))
    items = []
    for g in rows:
        d = _serialize(g, include_risk=True)
        d["cover"] = _cover(g["id"])
        items.append(d)
    return paged(total, page, page_size, items)


def detail(goods_id, viewer_user_id=None, viewer_role=0, count_view=True):
    g = db.query_one("SELECT * FROM goods WHERE id=? AND is_deleted=0", (goods_id,))
    if not g:
        raise NotFoundException("商品不存在")
    if count_view:
        db.execute("UPDATE goods SET view_count=COALESCE(view_count,0)+1 WHERE id=?", (goods_id,))
        g = db.query_one("SELECT * FROM goods WHERE id=?", (goods_id,))
    data = _serialize(g, include_risk=(viewer_role >= UserRole.CUSTOMER_SERVICE))
    if viewer_user_id:
        # 浏览记录（去重 + 保留最近 50 条）
        db.execute("DELETE FROM user_browse_log WHERE user_id=? AND goods_id=?", (viewer_user_id, goods_id))
        db.execute("INSERT INTO user_browse_log(user_id, goods_id) VALUES(?,?)", (viewer_user_id, goods_id))
        old = db.query_all(
            "SELECT id FROM user_browse_log WHERE user_id=? ORDER BY id DESC LIMIT -1 OFFSET 50",
            (viewer_user_id,))
        for r in old:
            db.execute("DELETE FROM user_browse_log WHERE id=?", (r["id"],))
        data["is_favorited"] = bool(db.query_one(
            "SELECT id FROM user_favorite WHERE user_id=? AND goods_id=?", (viewer_user_id, goods_id)))
    else:
        data["is_favorited"] = False
    seller = db.query_one("SELECT id, nickname, avatar, create_time, shop_name, merchant_status FROM user WHERE id=?",
                          (g["user_id"],))
    data["seller"] = seller
    cat = db.query_one("SELECT id, name, parent_id FROM category WHERE id=?", (g["category_id"],))
    path = ""
    if cat:
        path = cat["name"]
        if cat["parent_id"]:
            p = db.query_one("SELECT name FROM category WHERE id=?", (cat["parent_id"],))
            if p:
                path = p["name"] + " > " + cat["name"]
    data["category_name"] = cat["name"] if cat else ""
    data["category_path"] = path
    data["category_parent_id"] = cat["parent_id"] if cat else 0
    atts = db.query_all("SELECT * FROM goods_attachment WHERE goods_id=? AND is_deleted=0", (goods_id,))
    data["attachments"] = [
        {"id": a["id"], "attach_type": a["attach_type"], "file_path": a["file_path"],
         "parse_status": a["parse_status"]} for a in atts
    ]
    data["params"] = _parse_params(g.get("params_json"))
    return data


def off_shelf(user_id, goods_id):
    g = db.query_one("SELECT * FROM goods WHERE id=? AND user_id=? AND is_deleted=0", (goods_id, user_id))
    if not g:
        raise NotFoundException("商品不存在")
    db.execute("UPDATE goods SET status=?, update_time=datetime('now','localtime') WHERE id=?",
               (GoodsStatus.OFF_SHELF, goods_id))
    return {"ok": True}


def admin_list(status=None, page=1, page_size=20):
    where = ["is_deleted=0"]
    params = []
    if status is not None:
        where.append("status=?")
        params.append(int(status))
    where_sql = " AND ".join(where)
    total = db.query_one("SELECT COUNT(*) AS c FROM goods WHERE " + where_sql, tuple(params))["c"]
    rows = db.query_all(
        "SELECT * FROM goods WHERE " + where_sql + " ORDER BY id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    items = []
    for g in rows:
        d = _serialize(g, include_risk=True)
        d["cover"] = _cover(g["id"])
        items.append(d)
    return paged(total, page, page_size, items)


def audit(goods_id, audit_result, reject_reason, user_id, ip=None):
    g = db.query_one("SELECT * FROM goods WHERE id=? AND is_deleted=0", (goods_id,))
    if not g:
        raise NotFoundException("商品不存在")
    if audit_result == "PASS":
        db.execute("UPDATE goods SET status=?, audit_reject_reason=NULL,"
                   " update_time=datetime('now','localtime') WHERE id=?",
                   (GoodsStatus.ON_SHELF, goods_id))
    elif audit_result == "REJECT":
        db.execute("UPDATE goods SET status=?, audit_reject_reason=?,"
                   " update_time=datetime('now','localtime') WHERE id=?",
                   (GoodsStatus.DRAFT, reject_reason or "", goods_id))
    else:
        raise BizException("audit_result 必须为 PASS 或 REJECT", 400)
    audit_service.write(user_id, "商品审核", ip, "商品 %s 审核结果 %s" % (goods_id, audit_result))
    return {"ok": True}


# ---------- 收藏 ----------

def favorite_add(user_id, goods_id):
    g = db.query_one("SELECT id FROM goods WHERE id=? AND is_deleted=0", (goods_id,))
    if not g:
        raise NotFoundException("商品不存在")
    db.execute("INSERT OR IGNORE INTO user_favorite(user_id, goods_id) VALUES(?,?)", (user_id, goods_id))
    return {"ok": True, "is_favorited": True}


def favorite_remove(user_id, goods_id):
    db.execute("DELETE FROM user_favorite WHERE user_id=? AND goods_id=?", (user_id, goods_id))
    return {"ok": True, "is_favorited": False}


def favorite_list(user_id, page=1, page_size=20):
    total = db.query_one("SELECT COUNT(*) AS c FROM user_favorite WHERE user_id=?", (user_id,))["c"]
    rows = db.query_all(
        "SELECT g.*, f.create_time AS fav_time FROM user_favorite f"
        " JOIN goods g ON g.id=f.goods_id WHERE f.user_id=? AND g.is_deleted=0"
        " ORDER BY f.id DESC LIMIT ? OFFSET ?",
        (user_id, page_size, (page - 1) * page_size))
    items = []
    for r in rows:
        d = _with_cover(r)
        d["fav_time"] = r.get("fav_time")
        items.append(d)
    return paged(total, page, page_size, items)


# ---------- 相关/推荐 ----------

def related_goods(goods_id, limit=6):
    """相似商品：同类目优先，不足用热门补。"""
    g = db.query_one("SELECT category_id, title FROM goods WHERE id=? AND is_deleted=0", (goods_id,))
    if not g:
        return []
    rows = db.query_all(
        "SELECT * FROM goods WHERE category_id=? AND id!=? AND status=? AND is_deleted=0"
        " ORDER BY view_count DESC, id DESC LIMIT ?",
        (g["category_id"], goods_id, GoodsStatus.ON_SHELF, limit))
    items = [_with_cover(r) for r in rows]
    if len(items) < limit:
        exclude = [goods_id] + [it["id"] for it in items]
        ph = ",".join("?" * len(exclude))
        extra = db.query_all(
            "SELECT * FROM goods WHERE status=? AND is_deleted=0 AND id NOT IN (%s)"
            " ORDER BY view_count DESC, id DESC LIMIT ?" % ph,
            tuple([GoodsStatus.ON_SHELF] + exclude + [limit - len(items)]))
        items += [_with_cover(r) for r in extra]
    return items


def shop_info(user_id):
    """卖家店铺信息：卖家资料 + 在售商品。"""
    seller = db.query_one(
        "SELECT id, nickname, avatar, create_time, shop_name, merchant_status FROM user WHERE id=? AND is_deleted=0",
        (user_id,))
    if not seller:
        raise NotFoundException("卖家不存在")
    goods = db.query_all(
        "SELECT * FROM goods WHERE user_id=? AND status=? AND is_deleted=0 ORDER BY id DESC",
        (user_id, GoodsStatus.ON_SHELF))
    return {"seller": seller, "total": len(goods),
            "goods": [_with_cover(g) for g in goods]}


def recommend(user_id, page=1, page_size=8):
    """首页推荐：按收藏+浏览类目优先排序，分页返回（供无限滚动）。"""
    cat_ids = []
    if user_id:
        fav = db.query_all(
            "SELECT DISTINCT g.category_id FROM user_favorite f JOIN goods g ON g.id=f.goods_id WHERE f.user_id=?",
            (user_id,))
        browse = db.query_all(
            "SELECT DISTINCT g.category_id FROM user_browse_log b JOIN goods g ON g.id=b.goods_id WHERE b.user_id=?",
            (user_id,))
        cat_ids = list(dict.fromkeys([r["category_id"] for r in fav] + [r["category_id"] for r in browse]))
    all_goods = db.query_all(
        "SELECT * FROM goods WHERE status=? AND is_deleted=0"
        " ORDER BY COALESCE(view_count,0) DESC, id DESC",
        (GoodsStatus.ON_SHELF,))
    if cat_ids:
        cat_set = set(cat_ids)
        ordered = [g for g in all_goods if g["category_id"] in cat_set] + \
                  [g for g in all_goods if g["category_id"] not in cat_set]
    else:
        ordered = all_goods
    total = len(ordered)
    page = max(1, int(page))
    page_size = max(1, int(page_size))
    start = (page - 1) * page_size
    items = ordered[start:start + page_size]
    cats = []
    for cid in cat_ids[:6]:
        c = db.query_one("SELECT id, name, parent_id FROM category WHERE id=?", (cid,))
        if c:
            cats.append(c)
    if not cats:
        cats = db.query_all(
            "SELECT id, name, parent_id FROM category WHERE parent_id!=0 AND is_deleted=0"
            " ORDER BY id LIMIT 6")
    return {"categories": cats, "goods": [_with_cover(g) for g in items],
            "total": total, "page": page, "page_size": page_size,
            "has_more": start + page_size < total}
