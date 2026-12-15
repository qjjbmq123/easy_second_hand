# -*- coding: utf-8 -*-
"""用户账号、地址服务。"""
import re
from datetime import datetime, timedelta

from app import config
from app.core.auth import JwtUtil, PasswordUtil
from app.core.exceptions import AuthException, BizException, NotFoundException
from app.db import database as db
from app.models.constants import SourceType, UserRole

LOGIN_MAX_FAIL = 5
LOCK_MINUTES = 10
PHONE_RE = re.compile(r"1[3-9]\d{9}")


def _valid_phone(phone):
    return bool(phone) and bool(PHONE_RE.fullmatch(phone))


def _phone_register_count(phone):
    return db.query_one("SELECT COUNT(*) AS c FROM user WHERE phone=? AND is_deleted=0", (phone,))["c"]


def _public(user):
    if not user:
        return None
    return {"user_id": user["id"], "username": user["username"], "nickname": user["nickname"],
            "avatar": user["avatar"], "role": user["role"],
            "gender": user.get("gender") or 0, "birthday": user.get("birthday") or "",
            "email": user.get("email") or "", "phone": user.get("phone") or ""}


def register(username, password, nickname, phone=""):
    username = (username or "").strip()
    nickname = (nickname or "").strip() or username
    phone = (phone or "").strip()
    if not username or not password:
        raise BizException("用户名和密码不能为空", 400)
    if len(password) < 6:
        raise BizException("密码至少 6 位", 400)
    if not _valid_phone(phone):
        raise BizException("手机号格式不正确，应为 11 位中国大陆手机号", 400)
    if _phone_register_count(phone) >= config.MAX_ACCOUNTS_PER_PHONE:
        raise BizException("该手机号注册数量已达上限（%d 个）" % config.MAX_ACCOUNTS_PER_PHONE, 400)
    exists = db.query_one("SELECT id FROM user WHERE username=? AND is_deleted=0", (username,))
    if exists:
        raise BizException("用户名已存在", 400)
    uid = db.execute(
        "INSERT INTO user(username, password_hash, nickname, role, phone) VALUES(?,?,?,?,?)",
        (username, PasswordUtil.hash_password(password), nickname, UserRole.COMMON_USER, phone),
    )
    db.execute("INSERT INTO user_quota(user_id, gen_content_count, estimate_count) VALUES(?,?,?)",
               (uid, config.DEFAULT_GEN_CONTENT_QUOTA, config.DEFAULT_ESTIMATE_QUOTA))
    return {"user_id": uid, "username": username, "nickname": nickname, "role": 0}


def login(username, password):
    user = db.query_one("SELECT * FROM user WHERE username=? AND is_deleted=0", (username,))
    if not user:
        raise AuthException("用户名或密码错误")
    if user.get("lock_until"):
        try:
            lock_until = datetime.strptime(user["lock_until"], "%Y-%m-%d %H:%M:%S")
            if lock_until > datetime.now():
                raise BizException("账号已锁定，请 10 分钟后再试", 400)
        except ValueError:
            pass
    if not PasswordUtil.verify_password(password, user["password_hash"]):
        fail_cnt = (user["login_fail_cnt"] or 0) + 1
        if fail_cnt >= LOGIN_MAX_FAIL:
            lock_until = (datetime.now() + timedelta(minutes=LOCK_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
            db.execute("UPDATE user SET login_fail_cnt=0, lock_until=? WHERE id=?", (lock_until, user["id"]))
            raise BizException("连续失败次数过多，账号锁定 10 分钟", 400)
        db.execute("UPDATE user SET login_fail_cnt=? WHERE id=?", (fail_cnt, user["id"]))
        raise AuthException("用户名或密码错误")
    db.execute("UPDATE user SET login_fail_cnt=0, lock_until=NULL WHERE id=?", (user["id"],))
    token = JwtUtil.create_token(user["id"], user["role"])
    return {"token": token, "user_id": user["id"], "username": user["username"],
            "role": user["role"], "nickname": user["nickname"]}


def get_info(user_id):
    return _public(db.query_one("SELECT * FROM user WHERE id=?", (user_id,)))


def update_info(user_id, nickname=None, avatar=None, gender=None, birthday=None,
                email=None, phone=None):
    sets, params = [], []
    for col, val in (("nickname", nickname), ("avatar", avatar), ("birthday", birthday),
                     ("email", email), ("phone", phone)):
        if val is not None:
            sets.append("%s=?" % col)
            params.append(val)
    if gender is not None:
        sets.append("gender=?")
        try:
            params.append(int(gender))
        except (TypeError, ValueError):
            params.append(0)
    if sets:
        sets.append("update_time=datetime('now','localtime')")
        params.append(user_id)
        db.execute("UPDATE user SET %s WHERE id=?" % ", ".join(sets), tuple(params))
    return get_info(user_id)


def change_password(user_id, old_password, new_password):
    if not new_password or len(new_password) < 6:
        raise BizException("新密码至少 6 位", 400)
    user = db.query_one("SELECT password_hash FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    if not PasswordUtil.verify_password(old_password, user["password_hash"]):
        raise BizException("原密码错误", 400)
    db.execute("UPDATE user SET password_hash=?, update_time=datetime('now','localtime') WHERE id=?",
               (PasswordUtil.hash_password(new_password), user_id))
    return {"ok": True}


# ---------- 找回密码 ----------

def _verify_forgot(username, phone, email):
    """找回密码：用户名 + 手机号/邮箱中至少一项匹配（共两项以上）才通过。"""
    username = (username or "").strip()
    phone = (phone or "").strip()
    email = (email or "").strip().lower()
    user = db.query_one("SELECT * FROM user WHERE username=? AND is_deleted=0", (username,))
    if not user:
        raise BizException("账号不存在", 400)
    cnt = 1  # 用户名视为第一项
    if phone and (user.get("phone") or "").strip() == phone:
        cnt += 1
    if email and (user.get("email") or "").strip().lower() == email:
        cnt += 1
    if cnt < 2:
        raise BizException("验证未通过：需用户名 + 手机号/邮箱中至少一项匹配", 400)
    return user


def forgot_user_reset(username, phone, email, new_password):
    """两项验证通过后，用户直接重设密码。"""
    user = _verify_forgot(username, phone, email)
    if not new_password or len(new_password) < 6:
        raise BizException("新密码至少 6 位", 400)
    db.execute("UPDATE user SET password_hash=?, login_fail_cnt=0, lock_until=NULL,"
               " update_time=datetime('now','localtime') WHERE id=?",
               (PasswordUtil.hash_password(new_password), user["id"]))
    return {"ok": True}


def forgot_admin_reset_request(username, phone, email):
    """两项验证通过后，提交管理员重置申请（管理员统一重置为 p123456）。"""
    user = _verify_forgot(username, phone, email)
    db.execute("UPDATE user SET reset_requested=1 WHERE id=?", (user["id"],))
    return {"ok": True}


# ---------- 收货地址 ----------

def list_address(user_id):
    return db.query_all(
        "SELECT id, receiver_name, phone, province, city, district, detail, is_default"
        " FROM user_address WHERE user_id=? AND is_deleted=0 ORDER BY is_default DESC, id DESC",
        (user_id,),
    )


def add_address(user_id, receiver_name, phone, province, city, district, detail, is_default=False):
    if is_default:
        db.execute("UPDATE user_address SET is_default=0 WHERE user_id=?", (user_id,))
    aid = db.execute(
        "INSERT INTO user_address(user_id, receiver_name, phone, province, city, district, detail, is_default)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (user_id, receiver_name, phone, province, city, district, detail, 1 if is_default else 0),
    )
    return {"address_id": aid}


def update_address(user_id, address_id, **fields):
    addr = db.query_one("SELECT * FROM user_address WHERE id=? AND user_id=? AND is_deleted=0",
                        (address_id, user_id))
    if not addr:
        raise NotFoundException("地址不存在")
    if fields.get("is_default"):
        db.execute("UPDATE user_address SET is_default=0 WHERE user_id=?", (user_id,))
    sets = []
    params = []
    for k in ("receiver_name", "phone", "province", "city", "district", "detail"):
        if k in fields and fields[k] is not None:
            sets.append("%s=?" % k)
            params.append(fields[k])
    if "is_default" in fields and fields["is_default"] is not None:
        sets.append("is_default=?")
        params.append(1 if fields["is_default"] else 0)
    if sets:
        sets.append("update_time=datetime('now','localtime')")
        params.append(user_id)
        params.append(address_id)
        db.execute("UPDATE user_address SET %s WHERE user_id=? AND id=?" % ", ".join(sets), tuple(params))
    return {"ok": True}


def delete_address(user_id, address_id):
    db.execute("UPDATE user_address SET is_deleted=1 WHERE id=? AND user_id=?", (address_id, user_id))
    return {"ok": True}


# ---------- 管理端 ----------

def admin_list_users(page=1, page_size=20, keyword=""):
    where = "WHERE is_deleted=0"
    params = []
    if keyword:
        where += " AND (instr(lower(username), lower(?)) > 0 OR instr(lower(nickname), lower(?)) > 0)"
        params += [keyword, keyword]
    total = db.query_one("SELECT COUNT(*) AS c FROM user " + where, tuple(params))["c"]
    rows = db.query_all(
        "SELECT id, username, nickname, phone, role, reset_requested, create_time FROM user " + where +
        " ORDER BY id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]),
    )
    return total, rows


def admin_set_role(user_id, role):
    if role not in (UserRole.COMMON_USER, UserRole.CUSTOMER_SERVICE, UserRole.ADMIN):
        raise BizException("非法角色", 400)
    db.execute("UPDATE user SET role=?, update_time=datetime('now','localtime') WHERE id=?", (role, user_id))
    return {"ok": True}


def admin_reset_password(user_id):
    user = db.query_one("SELECT id FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    db.execute("UPDATE user SET password_hash=?, login_fail_cnt=0, lock_until=NULL, reset_requested=0,"
               " update_time=datetime('now','localtime') WHERE id=?",
               (PasswordUtil.hash_password(config.ADMIN_RESET_PASSWORD), user_id))
    return {"ok": True, "password": config.ADMIN_RESET_PASSWORD}


def admin_list_address(page=1, page_size=50, keyword=""):
    where = "a.is_deleted=0"
    params = []
    if keyword:
        where += (" AND (instr(lower(u.username), lower(?)) > 0 OR instr(lower(u.nickname), lower(?)) > 0"
                  " OR instr(lower(a.receiver_name), lower(?)) > 0 OR instr(a.phone, ?) > 0"
                  " OR instr(lower(a.province), lower(?)) > 0 OR instr(lower(a.city), lower(?)) > 0"
                  " OR instr(lower(a.district), lower(?)) > 0 OR instr(lower(a.detail), lower(?)) > 0)")
        params += [keyword] * 8
    total = db.query_one(
        "SELECT COUNT(*) AS c FROM user_address a JOIN user u ON u.id=a.user_id WHERE " + where,
        tuple(params))["c"]
    rows = db.query_all(
        "SELECT a.*, u.username, u.nickname FROM user_address a JOIN user u ON u.id=a.user_id"
        " WHERE " + where + " ORDER BY a.id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    return total, rows


def admin_update_address(address_id, receiver_name, phone, province, city, district, detail):
    db.execute(
        "UPDATE user_address SET receiver_name=?, phone=?, province=?, city=?, district=?, detail=?,"
        " update_time=datetime('now','localtime') WHERE id=?",
        (receiver_name, phone, province, city, district, detail, address_id))
    return {"ok": True}


def admin_delete_user(user_id):
    """管理员彻底删除账号（连带删除该用户全部关联数据）。"""
    user = db.query_one("SELECT id, role FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    if user["role"] == UserRole.ADMIN:
        raise BizException("不能删除管理员账号", 400)
    # 商品及附件、向量切片
    gids = [g["id"] for g in db.query_all("SELECT id FROM goods WHERE user_id=?", (user_id,))]
    if gids:
        ph = ",".join("?" * len(gids))
        aids = [a["id"] for a in db.query_all(
            "SELECT id FROM goods_attachment WHERE goods_id IN (%s)" % ph, tuple(gids))]
        if aids:
            aph = ",".join("?" * len(aids))
            db.execute("DELETE FROM kb_slice WHERE source_type=? AND source_id IN (%s)" % aph,
                       tuple([SourceType.GOODS_ATTACH] + aids))
            db.execute("DELETE FROM goods_attachment WHERE id IN (%s)" % aph, tuple(aids))
        db.execute("DELETE FROM goods WHERE id IN (%s)" % ph, tuple(gids))
    # 工单及附件
    wids = [w["id"] for w in db.query_all("SELECT id FROM workorder WHERE user_id=?", (user_id,))]
    if wids:
        wph = ",".join("?" * len(wids))
        db.execute("DELETE FROM workorder_attachment WHERE workorder_id IN (%s)" % wph, tuple(wids))
        db.execute("DELETE FROM workorder WHERE id IN (%s)" % wph, tuple(wids))
    # 订单（买家或卖家）
    db.execute('DELETE FROM "order" WHERE buyer_id=? OR seller_id=?', (user_id, user_id))
    # 聊天消息
    db.execute("DELETE FROM chat_message WHERE from_uid=? OR to_uid=?", (user_id, user_id))
    # 其它关联数据
    db.execute("DELETE FROM user_address WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM user_quota WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM user_ai_config WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM user_favorite WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM user_browse_log WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM merchant_apply WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM ai_call_log WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM mcp_call_log WHERE caller_user_id=?", (user_id,))
    db.execute("DELETE FROM agent_session WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM audit_log WHERE user_id=?", (user_id,))
    # 最后删除账号
    db.execute("DELETE FROM user WHERE id=?", (user_id,))
    return {"ok": True}
