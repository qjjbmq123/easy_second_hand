# -*- coding: utf-8 -*-
"""系统版本管理服务：列表 / 回退 / 模拟更新 + 按版本启用的功能开关。"""
import re

from app.core.exceptions import BizException
from app.db import database as db

# 版本演进顺序（用于比较版本高低）
VERSION_ORDER = ["v1.0.0", "v1.1.0", "v1.2.0", "v2.0.0", "v2.1.0"]

# 功能清单：feature_key -> (首次引入的版本, 说明)
FEATURES = {
    "goods": ("v1.0.0", "商品交易"),
    "order": ("v1.0.0", "订单交易"),
    "chat": ("v1.0.0", "站内私聊"),
    "ai": ("v1.1.0", "AI 文案生成与行情估价"),
    "favorite": ("v1.2.0", "商品收藏"),
    "recommend": ("v1.2.0", "个性化推荐"),
    "shop": ("v1.2.0", "卖家店铺"),
    "report": ("v1.2.0", "商品举报"),
    "params": ("v2.0.0", "商品参数表"),
    "pay": ("v2.0.0", "模拟支付"),
    "ad": ("v2.0.0", "侧边广告位"),
    "notify": ("v2.0.0", "消息红点与音效提醒"),
    "version": ("v2.0.0", "版本管理与页脚版本栏"),
    "merchant": ("v2.1.0", "商户入驻"),
    "address3": ("v2.1.0", "收货地址三级联动"),
    "order_detail": ("v2.1.0", "订单详情/售后/投诉"),
    "account_ai": ("v2.1.0", "账号级 AI 接入配置"),
}


def _version_index(ver):
    return VERSION_ORDER.index(ver) if ver in VERSION_ORDER else len(VERSION_ORDER) - 1


def active_features(current):
    """返回当前版本应启用的功能开关字典。"""
    idx = _version_index(current or "")
    out = {}
    for key, (since, _label) in FEATURES.items():
        out[key] = _version_index(since) <= idx
    return out


def is_feature_active(feature_key):
    """判断某功能在当前版本是否启用（供接口层做硬拦截）。"""
    current = db.query_one("SELECT version FROM app_version WHERE is_current=1")
    return active_features((current or {}).get("version", "")).get(feature_key, True)


def list_versions():
    rows = db.query_all("SELECT * FROM app_version ORDER BY id DESC")
    current = db.query_one("SELECT version FROM app_version WHERE is_current=1")
    cur = (current or {}).get("version", "")
    return {"current": cur, "list": rows, "features": active_features(cur),
            "feature_labels": {k: v[1] for k, v in FEATURES.items()}}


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
