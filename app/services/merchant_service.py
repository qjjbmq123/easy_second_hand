# -*- coding: utf-8 -*-
"""商户入驻服务：材料上传 + AI 粗审标红 + 人工复核（通过/打回）。"""
import hashlib
import json

from app.core.exceptions import BizException, NotFoundException
from app.db import database as db
from app.utils import file_helper

MERCHANT_NONE = 0
MERCHANT_PENDING = 1
MERCHANT_APPROVED = 2

APPLY_PENDING = 0
APPLY_APPROVED = 1
APPLY_REJECTED = 2


def _mock_review_material(path, original_name=""):
    """模拟 AI 粗审：返回 {file, risk, reason}；risk=high 表示标红。"""
    name = (original_name or "").lower()
    if "fake" in name or "ps" in name or "假" in name or "盗" in name:
        return {"file": path, "risk": "high", "reason": "文件名疑似伪造/PS 痕迹"}
    if "身份证" in name or "营业执照" in name or "执照" in name or "idcard" in name or "id_card" in name:
        return {"file": path, "risk": "high", "reason": "证件类材料需重点人工核验"}
    if int(hashlib.md5((path or "").encode("utf-8")).hexdigest(), 16) % 4 == 0:
        return {"file": path, "risk": "high", "reason": "图像清晰度不足，疑似翻拍/截图"}
    return {"file": path, "risk": "normal", "reason": ""}


def apply(user_id, shop_name, files=None):
    shop_name = (shop_name or "").strip()
    if not shop_name:
        raise BizException("请填写店铺名称", 400)
    files = files or []
    if not files:
        raise BizException("请上传入驻佐证材料（营业执照/身份证/门店照片等）", 400)
    user = db.query_one("SELECT merchant_status FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    if user["merchant_status"] == MERCHANT_APPROVED:
        raise BizException("您已是认证商户", 400)
    items = []
    for f in files:
        original = f.filename or ""
        p = file_helper.save_evidence(f)
        items.append((p, original))
    reviews = [_mock_review_material(p, orig) for p, orig in items]
    paths = [p for p, _ in items]
    db.execute(
        "INSERT INTO merchant_apply(user_id, shop_name, status, materials_json, ai_review_json)"
        " VALUES(?,?,?,?,?)"
        " ON CONFLICT(user_id) DO UPDATE SET shop_name=excluded.shop_name, status=0,"
        " materials_json=excluded.materials_json, ai_review_json=excluded.ai_review_json,"
        " reject_reason=NULL, update_time=datetime('now','localtime')",
        (user_id, shop_name, APPLY_PENDING, json.dumps(paths, ensure_ascii=False),
         json.dumps(reviews, ensure_ascii=False)))
    db.execute("UPDATE user SET shop_name=?, merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
               (shop_name, MERCHANT_PENDING, user_id))
    return {"merchant_status": MERCHANT_PENDING, "shop_name": shop_name, "ai_review": reviews}


def get_status(user_id):
    user = db.query_one("SELECT shop_name, merchant_status FROM user WHERE id=?", (user_id,))
    return {"shop_name": (user or {}).get("shop_name") or "",
            "merchant_status": (user or {}).get("merchant_status") or 0}


def admin_list(status=None):
    sql = ("SELECT a.*, u.username, u.nickname FROM merchant_apply a JOIN user u ON u.id=a.user_id")
    params = ()
    if status is not None:
        sql += " WHERE a.status=?"
        params = (int(status),)
    sql += " ORDER BY a.status ASC, a.id DESC"
    rows = db.query_all(sql, params)
    for r in rows:
        r["materials"] = json.loads(r["materials_json"] or "[]")
        r["ai_review"] = json.loads(r["ai_review_json"] or "[]")
        r.pop("materials_json", None)
        r.pop("ai_review_json", None)
    return rows


def admin_audit(user_id, approve, reason=""):
    user = db.query_one("SELECT id FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    if approve:
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_APPROVED, user_id))
        db.execute("UPDATE merchant_apply SET status=?, reject_reason=NULL,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_APPROVED, user_id))
    else:
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_NONE, user_id))
        db.execute("UPDATE merchant_apply SET status=?, reject_reason=?,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_REJECTED, reason or "", user_id))
    return {"user_id": user_id, "merchant_status": MERCHANT_APPROVED if approve else MERCHANT_NONE}
