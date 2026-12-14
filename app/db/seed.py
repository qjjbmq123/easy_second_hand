# -*- coding: utf-8 -*-
"""数据库初始化 + 种子数据。"""
import json

from app import config
from app.core.auth import PasswordUtil
from app.db import database as db
from app.models.constants import (
    AttachParseStatus, AttachType, GoodsStatus, OrderStatus, SourceType, UserRole,
)

# 平台交易规则（向量化入库，供导购/客服问答检索）
PLATFORM_RULES = [
    "平台交易规则：本平台所有交易建议通过站内聊天沟通并保留记录，请勿脱离平台私下转账交易，谨防诈骗。",
    "发货规则：卖家应在订单状态变更为待发货后48小时内发货，并在聊天中提供物流单号；逾期买家可申请退款。",
    "退款规则：买家收货后如商品与描述严重不符，可在7日内发起退款申请；平台客服将介入核实聊天记录与举证材料。",
    "验机建议：购买二手数码产品建议当面验机或录制开箱视频，重点检查屏幕、电池、进水、维修史与序列号。",
    "禁售清单：平台禁止交易管制刀具、枪支弹药、毒品、假币、盗版、发票代开等违禁物品；违者封号并上报。",
    "隐私保护：请勿在商品描述或聊天中公开手机号、身份证号、银行卡号等个人敏感信息。",
    "纠纷处理：发生纠纷时请在订单详情中提交工单并上传聊天截图、购买凭证等举证材料，AI 摘要仅供客服参考。",
]


def _seed_categories():
    if db.query_one("SELECT id FROM category LIMIT 1"):
        return
    cats = [
        (1, "数码产品", 0, 1),
        (2, "手机", 1, 1),
        (3, "笔记本", 1, 2),
        (4, "平板", 1, 3),
        (5, "摄影摄像", 1, 4),
        (6, "家用电器", 0, 2),
        (7, "厨房电器", 6, 1),
        (8, "生活电器", 6, 2),
        (9, "图书音像", 0, 3),
        (10, "服饰鞋包", 0, 4),
        (11, "运动户外", 0, 5),
        (12, "家居家具", 0, 6),
        (13, "其他闲置", 0, 7),
    ]
    for cid, name, pid, sort in cats:
        db.execute(
            "INSERT INTO category(id, name, parent_id, sort) VALUES(?,?,?,?)",
            (cid, name, pid, sort),
        )


def _seed_users():
    if db.query_one("SELECT id FROM user LIMIT 1"):
        return
    pwd = PasswordUtil.hash_password("p@ssw0rd")
    users = [
        ("admin", "平台管理员", UserRole.ADMIN),
        ("service", "平台客服小悠", UserRole.CUSTOMER_SERVICE),
        ("demo", "演示买家", UserRole.COMMON_USER),
        ("seller", "演示卖家", UserRole.COMMON_USER),
    ]
    for username, nickname, role in users:
        uid = db.execute(
            "INSERT INTO user(username, password_hash, nickname, role) VALUES(?,?,?,?)",
            (username, pwd, nickname, role),
        )
        db.execute(
            "INSERT INTO user_quota(user_id, gen_content_count, estimate_count) VALUES(?,?,?)",
            (uid, config.DEFAULT_GEN_CONTENT_QUOTA, config.DEFAULT_ESTIMATE_QUOTA),
        )


def _seed_config():
    defaults = {
        "site_name": "悠闲二手流转平台",
        "slogan": "AI 辅助 · 安心流转",
        "gen_content_default": config.DEFAULT_GEN_CONTENT_QUOTA,
        "estimate_default": config.DEFAULT_ESTIMATE_QUOTA,
        "notice": "AI 估价、文案、摘要仅供辅助参考，不构成定价与判责依据。",
    }
    for k, v in defaults.items():
        if not db.query_one("SELECT cfg_key FROM system_config WHERE cfg_key=?", (k,)):
            db.execute(
                "INSERT INTO system_config(cfg_key, cfg_value) VALUES(?,?)",
                (k, json.dumps(v, ensure_ascii=False)),
            )


def _seed_goods():
    if db.query_one("SELECT id FROM goods LIMIT 1"):
        return
    from app.db import demo_goods
    from app.services import kb_service
    for g in demo_goods.DEMO_GOODS:
        gid = db.execute(
            "INSERT INTO goods(user_id, category_id, title, price, condition_desc, trade_type,"
            " description, status, ai_risk_tag, brand, model, free_shipping, condition_level, params_json)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (g["user_id"], g["category_id"], g["title"], g["price"], g["condition_desc"],
             g["trade_type"], g["description"], g["status"], g["ai_risk_tag"], g["brand"],
             g["model"], g["free_shipping"], g["condition_level"],
             json.dumps(g.get("params") or [], ensure_ascii=False)))
        first_aid = None
        for name in (g.get("images") or []):
            aid = db.execute(
                "INSERT INTO goods_attachment(goods_id, attach_type, file_path, parse_status)"
                " VALUES(?,?,?,?)",
                (gid, AttachType.IMAGE, "/static/img/goods/" + name, AttachParseStatus.SUCCESS))
            if first_aid is None:
                first_aid = aid
        if first_aid and g["status"] == GoodsStatus.ON_SHELF:
            kb_service.add_slices(SourceType.GOODS_ATTACH, first_aid, None,
                                  (g["title"] or "") + " " + (g["description"] or ""))


def _seed_rules_and_index():
    """平台规则入库并构建向量索引。"""
    if db.query_one("SELECT id FROM kb_slice WHERE source_type=?", (SourceType.RULE_DOC,)):
        return
    # 延迟导入，避免启动循环依赖
    from app.services import kb_service
    for i, text in enumerate(PLATFORM_RULES):
        kb_service.add_slices(SourceType.RULE_DOC, i + 1, None, text)
    kb_service.persist_index()


def _seed_demo_activity():
    """演示历史数据：收货地址、聊天记录（含未读）、历史订单。"""
    demo = db.query_one("SELECT id FROM user WHERE username='demo'")
    seller = db.query_one("SELECT id FROM user WHERE username='seller'")
    if not demo or not seller:
        return
    demo_id, seller_id = demo["id"], seller["id"]
    # 收货地址
    if not db.query_one("SELECT id FROM user_address WHERE user_id=?", (demo_id,)):
        db.execute(
            "INSERT INTO user_address(user_id, receiver_name, phone, province, city, district, detail, is_default)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (demo_id, "演示买家", "13800138000", "福建省", "漳州市", "芗城区", "闽南师范大学 学生公寓 1 栋 101", 1))
    # 聊天记录（最后两条为未读）
    if not db.query_one("SELECT id FROM chat_message LIMIT 1"):
        msgs = [
            (demo_id, seller_id, "你好，请问 iPhone 还在吗？", 1),
            (seller_id, demo_id, "在的，成色如图，功能都正常。", 1),
            (demo_id, seller_id, "能包邮吗？", 1),
            (seller_id, demo_id, "可以，偏远地区除外。", 1),
            (demo_id, seller_id, "好的，那我下单了。", 1),
            (seller_id, demo_id, "好的，今天安排发货。", 0),
            (seller_id, demo_id, "另外这台也看看吧，成色更好。", 0),
        ]
        for f, t, c, r in msgs:
            db.execute(
                "INSERT INTO chat_message(from_uid, to_uid, msg_type, content, is_read) VALUES(?,?,?,?,?)",
                (f, t, 0, c, r))
    # 历史订单（各状态）
    if not db.query_one('SELECT id FROM "order" LIMIT 1'):
        address_json = json.dumps({
            "receiver_name": "演示买家", "phone": "13800138000",
            "province": "福建省", "city": "漳州市", "district": "芗城区", "detail": "闽南师范大学 学生公寓 1 栋 101",
        }, ensure_ascii=False)
        items = [
            ("Huawei/华为 MatePad", OrderStatus.COMPLETED),
            ("XIANKE/先科 电饭煲", OrderStatus.WAIT_RECEIVE),
            ("Apple/苹果 iPhone 16 Pro", OrderStatus.WAIT_PAY),
        ]
        for i, (title, status) in enumerate(items, 1):
            g = db.query_one("SELECT id, price FROM goods WHERE title=? AND is_deleted=0", (title,))
            if not g:
                continue
            order_no = "ORD20261117%03d" % (100 + i)
            db.execute(
                'INSERT INTO "order"(buyer_id, seller_id, goods_id, order_no, pay_price, status, address_json)'
                ' VALUES(?,?,?,?,?,?,?)',
                (demo_id, seller_id, g["id"], order_no, g["price"], status, address_json))
            db.execute("UPDATE goods SET status=? WHERE id=?", (GoodsStatus.SOLD_OUT, g["id"]))


def _seed_versions():
    versions = [
        ("v1.0.0", "初始版本：商品/订单/聊天基础功能", 0),
        ("v1.1.0", "新增 AI 文案生成与行情估价", 0),
        ("v1.2.0", "新增收藏、个性化推荐、卖家店铺、商品举报", 0),
        ("v2.0.0", "新增参数表、模拟支付、侧边广告位、消息红点提醒", 0),
        ("v2.1.0", "商户入驻、订单详情售后投诉、地址三级联动、账号级AI接入、版本回退增强", 0),
    ]
    for v, note, cur in versions:
        if not db.query_one("SELECT id FROM app_version WHERE version=?", (v,)):
            db.execute("INSERT INTO app_version(version, note, is_current) VALUES(?,?,?)", (v, note, cur))
    # 确保始终存在一个当前版本（老库升级时补设）
    if not db.query_one("SELECT id FROM app_version WHERE is_current=1"):
        db.execute("UPDATE app_version SET is_current=1 WHERE version='v2.1.0'")


def _seed_merchants():
    """模拟商户入驻：华硕/小米官方旗舰店（已认证）+ 在售商品（素材来自网络查询）。"""
    merchants = [
        ("asus_official", "华硕官方旗舰店"),
        ("xiaomi_official", "小米官方旗舰店"),
    ]
    ids = {}
    for username, shop_name in merchants:
        u = db.query_one("SELECT id FROM user WHERE username=?", (username,))
        if u:
            ids[username] = u["id"]
        else:
            uid = db.execute(
                "INSERT INTO user(username, password_hash, nickname, role, shop_name, merchant_status)"
                " VALUES(?,?,?,?,?,?)",
                (username, PasswordUtil.hash_password("p@ssw0rd"), shop_name,
                 UserRole.COMMON_USER, shop_name, 2))
            ids[username] = uid
    for uid in ids.values():
        if not db.query_one("SELECT id FROM user_quota WHERE user_id=?", (uid,)):
            db.execute("INSERT INTO user_quota(user_id, gen_content_count, estimate_count) VALUES(?,?,?)",
                       (uid, config.DEFAULT_GEN_CONTENT_QUOTA, config.DEFAULT_ESTIMATE_QUOTA))
    if db.query_one("SELECT id FROM goods WHERE user_id=? AND is_deleted=0", (ids["asus_official"],)):
        return
    from app.services import kb_service
    goods = [
        dict(uid=ids["asus_official"], category_id=3, title="华硕 ROG 幻16 Air 锐龙AI版 2024", price=14499.0,
             brand="华硕", model="ROG 幻16 Air",
             desc="华硕 ROG 幻16 Air 锐龙AI版：AMD 锐龙 AI 9 HX 370 处理器，32GB LPDDR5X + 1TB SSD，RTX 4060 独显，16英寸 2.5K 240Hz OLED 屏，1.85kg 轻薄机身，三风扇冰川散热。官方旗舰店正品，全国联保。",
             params=[{"name": "处理器", "value": "锐龙AI 9 HX 370"}, {"name": "内存", "value": "32G"},
                     {"name": "硬盘", "value": "1TB SSD"}, {"name": "显卡", "value": "RTX 4060"},
                     {"name": "屏幕", "value": "16寸 2.5K 240Hz"}]),
        dict(uid=ids["asus_official"], category_id=13, title="华硕 TUF Gaming RTX 4070 OC 12G 显卡", price=4999.0,
             brand="华硕", model="TUF RTX 4070 OC",
             desc="华硕 TUF Gaming GeForce RTX 4070 OC 12GB GDDR6X 显卡，三风扇散热、双 BIOS、金属强化背板。官方正品，全国联保。",
             params=[{"name": "显存", "value": "12G GDDR6X"}, {"name": "接口", "value": "PCIe 4.0"}]),
        dict(uid=ids["xiaomi_official"], category_id=2, title="小米 14 Ultra 5G手机 骁龙8 Gen3", price=6499.0,
             brand="小米", model="14 Ultra",
             desc="小米 14 Ultra：第三代骁龙8 平台，6.73英寸 2K 全等深微曲屏，徕卡光学全明星四摄（1英寸可变光圈主摄），5300mAh 电池 + 90W 快充，IP68 防水，支持双向卫星通信。官方旗舰店正品。",
             params=[{"name": "处理器", "value": "骁龙8 Gen3"}, {"name": "内存", "value": "16G"},
                     {"name": "硬盘", "value": "512G"}, {"name": "屏幕", "value": "6.73寸 2K"},
                     {"name": "电池", "value": "5300mAh"}]),
        dict(uid=ids["xiaomi_official"], category_id=4, title="小米平板 6S Pro 12.4英寸 8+256G", price=2999.0,
             brand="小米", model="平板 6S Pro",
             desc="小米平板 6S Pro：12.4英寸 3K 144Hz 大屏，第二代骁龙8，10000mAh 电池 + 120W 快充，支持键盘和手写笔。官方正品，全国联保。",
             params=[{"name": "处理器", "value": "骁龙8 Gen2"}, {"name": "内存", "value": "8G"},
                     {"name": "硬盘", "value": "256G"}, {"name": "屏幕", "value": "12.4寸 3K"}]),
    ]
    for g in goods:
        gid = db.execute(
            "INSERT INTO goods(user_id, category_id, title, price, condition_desc, trade_type, description,"
            " status, ai_risk_tag, brand, model, free_shipping, condition_level, params_json)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (g["uid"], g["category_id"], g["title"], g["price"], "全新", 0, g["desc"],
             GoodsStatus.ON_SHELF, "", g["brand"], g["model"], 1, 0,
             json.dumps(g["params"], ensure_ascii=False)))
        aid = db.execute(
            "INSERT INTO goods_attachment(goods_id, attach_type, file_path, parse_status) VALUES(?,?,?,?)",
            (gid, AttachType.IMAGE, "/static/img/official.svg", AttachParseStatus.SUCCESS))
        kb_service.add_slices(SourceType.GOODS_ATTACH, aid, None,
                              (g["title"] or "") + " " + (g["desc"] or ""))


def _seed_merchant_applications():
    """两个演示商户入驻申请：一个材料无问题，一个 AI 标红需人工复核。"""
    applicants = [
        {
            "username": "lenovo_official",
            "nickname": "联想官方旗舰店",
            "shop_name": "联想官方旗舰店",
            "materials": ["/static/img/goods/p021_1.jpg", "/static/img/goods/p021_2.jpg",
                          "/static/img/goods/p021_3.jpg"],
            "reviews": [
                {"file": "/static/img/goods/p021_1.jpg", "risk": "normal", "reason": ""},
                {"file": "/static/img/goods/p021_2.jpg", "risk": "normal", "reason": ""},
                {"file": "/static/img/goods/p021_3.jpg", "risk": "normal", "reason": ""},
            ],
        },
        {
            "username": "apple_official",
            "nickname": "苹果官方旗舰店",
            "shop_name": "苹果官方旗舰店",
            "materials": ["/static/img/goods/p012_1.jpg", "/static/img/goods/p012_2.jpg",
                          "/static/img/goods/p012_3.jpg", "/static/img/goods/p012_4.jpg"],
            "reviews": [
                {"file": "/static/img/goods/p012_1.jpg", "risk": "normal", "reason": ""},
                {"file": "/static/img/goods/p012_2.jpg", "risk": "high", "reason": "图像清晰度不足，疑似翻拍/截图，需人工复核"},
                {"file": "/static/img/goods/p012_3.jpg", "risk": "high", "reason": "文件名疑似伪造/PS 痕迹"},
                {"file": "/static/img/goods/p012_4.jpg", "risk": "normal", "reason": ""},
            ],
        },
    ]
    for a in applicants:
        if db.query_one("SELECT id FROM user WHERE username=?", (a["username"],)):
            continue
        uid = db.execute(
            "INSERT INTO user(username, password_hash, nickname, role, shop_name, merchant_status)"
            " VALUES(?,?,?,?,?,?)",
            (a["username"], PasswordUtil.hash_password("p@ssw0rd"), a["nickname"],
             UserRole.COMMON_USER, a["shop_name"], 1))
        if not db.query_one("SELECT id FROM user_quota WHERE user_id=?", (uid,)):
            db.execute("INSERT INTO user_quota(user_id, gen_content_count, estimate_count) VALUES(?,?,?)",
                       (uid, config.DEFAULT_GEN_CONTENT_QUOTA, config.DEFAULT_ESTIMATE_QUOTA))
        db.execute(
            "INSERT INTO merchant_apply(user_id, shop_name, status, materials_json, ai_review_json)"
            " VALUES(?,?,?,?,?)",
            (uid, a["shop_name"], 0, json.dumps(a["materials"], ensure_ascii=False),
             json.dumps(a["reviews"], ensure_ascii=False)))


def seed_if_empty():
    """幂等初始化：首次启动写入种子数据。"""
    _seed_categories()
    _seed_users()
    _seed_config()
    _seed_goods()
    _seed_rules_and_index()
    _seed_merchants()
    _seed_merchant_applications()
    _seed_demo_activity()
    _seed_versions()
