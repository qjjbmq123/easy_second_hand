# -*- coding: utf-8 -*-
"""商户入驻服务：材料上传 + AI 初审分级 + 管理员确认/人工复核 + 申诉。"""
import hashlib
import json

from app.core.exceptions import BizException, NotFoundException
from app.db import database as db
from app.utils import file_helper

MERCHANT_NONE = 0
MERCHANT_PENDING = 1
MERCHANT_APPROVED = 2

# 申请状态机
APPLY_PENDING_CONFIRM = 0  # AI 通过，待管理员确认
APPLY_PENDING_REVIEW = 1   # AI 标红，待人工复核
APPLY_AI_REJECTED = 2      # AI 自动打回（明显漏洞），可申诉
APPLY_APPEALED = 3         # 申诉待核对
APPLY_APPROVED = 4         # 已通过
APPLY_REJECTED = 5         # 已打回

APPLY_STATUS_LABELS = {
    0: "待管理员确认", 1: "待人工复核", 2: "AI 已打回",
    3: "申诉待核对", 4: "已通过", 5: "已打回",
}


def _mock_review_material(path, original_name=""):
    """模拟 AI 初审：risk 分为 normal / suspect(标红) / obvious(明显漏洞)。"""
    name = (original_name or "").lower()
    if "fake" in name or "假" in name or "盗" in name or "代开" in name or "伪造" in name:
        return {"file": path, "risk": "obvious", "reason": "文件名疑似伪造/盗用材料"}
    if "ps" in name:
        return {"file": path, "risk": "suspect", "reason": "疑似 PS 处理痕迹"}
    if "身份证" in name or "营业执照" in name or "执照" in name or "idcard" in name or "id_card" in name:
        return {"file": path, "risk": "suspect", "reason": "证件类材料需重点人工核验"}
    if int(hashlib.md5((path or "").encode("utf-8")).hexdigest(), 16) % 4 == 0:
        return {"file": path, "risk": "suspect", "reason": "图像清晰度不足，疑似翻拍/截图"}
    return {"file": path, "risk": "normal", "reason": ""}


def _ai_verdict(reviews):
    risks = [r.get("risk") for r in reviews]
    if "obvious" in risks:
        return "reject"   # 明显漏洞 → AI 自动打回
    if "suspect" in risks:
        return "suspect"  # 疑似问题 → 标红转人工复核
    return "pass"         # 无问题 → 待管理员确认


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
    verdict = _ai_verdict(reviews)
    if verdict == "reject":
        status, notify, mstatus = APPLY_AI_REJECTED, 1, MERCHANT_NONE
    elif verdict == "suspect":
        status, notify, mstatus = APPLY_PENDING_REVIEW, 0, MERCHANT_PENDING
    else:
        status, notify, mstatus = APPLY_PENDING_CONFIRM, 0, MERCHANT_PENDING
    db.execute(
        "INSERT INTO merchant_apply(user_id, shop_name, status, materials_json, ai_review_json, ai_verdict, notify_admin)"
        " VALUES(?,?,?,?,?,?,?)"
        " ON CONFLICT(user_id) DO UPDATE SET shop_name=excluded.shop_name, status=excluded.status,"
        " materials_json=excluded.materials_json, ai_review_json=excluded.ai_review_json,"
        " ai_verdict=excluded.ai_verdict, reject_reason=NULL, appeal_reason=NULL,"
        " notify_admin=excluded.notify_admin, update_time=datetime('now','localtime')",
        (user_id, shop_name, status, json.dumps(paths, ensure_ascii=False),
         json.dumps(reviews, ensure_ascii=False), verdict, notify))
    db.execute("UPDATE user SET shop_name=?, merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
               (shop_name, mstatus, user_id))
    return {"merchant_status": mstatus, "shop_name": shop_name, "ai_review": reviews, "ai_verdict": verdict}


def get_status(user_id):
    user = db.query_one("SELECT shop_name, merchant_status FROM user WHERE id=?", (user_id,))
    app = db.query_one("SELECT status, ai_verdict, appeal_reason, reject_reason FROM merchant_apply WHERE user_id=?",
                       (user_id,))
    return {
        "shop_name": (user or {}).get("shop_name") or "",
        "merchant_status": (user or {}).get("merchant_status") or 0,
        "apply_status": (app or {}).get("status"),
        "apply_status_label": APPLY_STATUS_LABELS.get((app or {}).get("status"), ""),
        "ai_verdict": (app or {}).get("ai_verdict") or "",
        "appeal_reason": (app or {}).get("appeal_reason") or "",
        "reject_reason": (app or {}).get("reject_reason") or "",
    }


def appeal(user_id, reason=""):
    """商户对 AI 自动打回的材料进行申诉。"""
    app = db.query_one("SELECT * FROM merchant_apply WHERE user_id=?", (user_id,))
    if not app:
        raise NotFoundException("申请不存在")
    if app["status"] != APPLY_AI_REJECTED:
        raise BizException("仅 AI 打回的申请可申诉", 400)
    reason = (reason or "").strip()
    if not reason:
        raise BizException("请填写申诉理由", 400)
    db.execute("UPDATE merchant_apply SET status=?, appeal_reason=?, notify_admin=1,"
               " update_time=datetime('now','localtime') WHERE user_id=?",
               (APPLY_APPEALED, reason, user_id))
    db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
               (MERCHANT_PENDING, user_id))
    return {"ok": True, "status": APPLY_APPEALED}


def admin_list(status=None):
    sql = "SELECT a.*, u.username, u.nickname FROM merchant_apply a JOIN user u ON u.id=a.user_id"
    params = ()
    if status is not None:
        sql += " WHERE a.status=?"
        params = (int(status),)
    sql += " ORDER BY a.status ASC, a.id DESC"
    rows = db.query_all(sql, params)
    for r in rows:
        r["materials"] = json.loads(r["materials_json"] or "[]")
        r["ai_review"] = json.loads(r["ai_review_json"] or "[]")
        r["status_label"] = APPLY_STATUS_LABELS.get(r["status"], str(r["status"]))
        r.pop("materials_json", None)
        r.pop("ai_review_json", None)
    return rows


def mark_read(user_id):
    """管理员查看后清除通知标记。"""
    db.execute("UPDATE merchant_apply SET notify_admin=0 WHERE user_id=?", (user_id,))
    return {"ok": True}


def admin_audit(user_id, action, reason=""):
    """管理员处理：approve(通过) / reject(打回) / verify_approve(申诉核对通过→转人工复核) / verify_reject(申诉核对不通过) / cancel(取消认证)。"""
    app = db.query_one("SELECT * FROM merchant_apply WHERE user_id=?", (user_id,))
    if not app:
        raise NotFoundException("申请不存在")
    reason = (reason or "").strip()
    if action == "approve":
        if app["status"] not in (APPLY_PENDING_CONFIRM, APPLY_PENDING_REVIEW):
            raise BizException("当前状态不可通过", 400)
        db.execute("UPDATE merchant_apply SET status=?, reject_reason=NULL, notify_admin=0,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_APPROVED, user_id))
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_APPROVED, user_id))
    elif action == "reject":
        if app["status"] not in (APPLY_PENDING_CONFIRM, APPLY_PENDING_REVIEW):
            raise BizException("当前状态不可打回", 400)
        db.execute("UPDATE merchant_apply SET status=?, reject_reason=?, notify_admin=0,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_REJECTED, reason or "", user_id))
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_NONE, user_id))
    elif action == "verify_approve":
        if app["status"] != APPLY_APPEALED:
            raise BizException("当前状态不可核对", 400)
        db.execute("UPDATE merchant_apply SET status=?, notify_admin=0,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_PENDING_REVIEW, user_id))
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_PENDING, user_id))
    elif action == "verify_reject":
        if app["status"] != APPLY_APPEALED:
            raise BizException("当前状态不可核对", 400)
        db.execute("UPDATE merchant_apply SET status=?, reject_reason=?, notify_admin=0,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_REJECTED, reason or "申诉核对未通过", user_id))
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_NONE, user_id))
    elif action == "cancel":
        if app["status"] != APPLY_APPROVED:
            raise BizException("当前状态不可取消认证", 400)
        db.execute("UPDATE merchant_apply SET status=?, notify_admin=0,"
                   " update_time=datetime('now','localtime') WHERE user_id=?",
                   (APPLY_REJECTED, user_id))
        db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (MERCHANT_NONE, user_id))
    else:
        raise BizException("未知操作", 400)
    return {"ok": True}
