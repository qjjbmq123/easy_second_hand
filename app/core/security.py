# -*- coding: utf-8 -*-
"""风控关键词检测与内容安全工具。AI 仅标记，不拦截；违禁高危需人工复核。"""

# 诱导脱离平台交易话术（命中仅标记，不拦截消息发送）
OFFLINE_TRADE_KEYWORDS = [
    "微信", "weixin", "wechat", "vx", "v信", "wx", "加微信",
    "qq", "加q", "加我", "加扣扣",
    "支付宝", "zfb", "转账", "线下", "见面交易", "面交",
    "银行卡", "卡号", "私下", "现金", "扫码",
    "电话联系", "加v", "v我",
]

# 疑似违禁 / 禁售内容
FORBIDDEN_KEYWORDS = [
    "管制刀具", "枪支", "弹药", "毒品", "冰毒", "麻古", "大麻",
    "假钞", "假币", "盗版", "发票代开", "赌博", "博彩",
    "窃听器", "违禁品", "色情", "淫秽", "翻墙",
]


def detect_risk(text):
    """聊天风险检测。返回 (risk_flag, risk_tags)。"""
    if not text:
        return 0, ""
    text_lower = text.lower()
    tags = []
    for kw in OFFLINE_TRADE_KEYWORDS:
        if kw in text_lower:
            tags.append("疑似引导线下交易")
            break
    for kw in FORBIDDEN_KEYWORDS:
        if kw in text_lower:
            tags.append("疑似违禁内容")
            break
    if tags:
        return 1, ",".join(sorted(set(tags)))
    return 0, ""


def detect_forbidden(text):
    """商品 AI 预审：返回风险标签列表（仅标记，不直接拦截）。"""
    if not text:
        return []
    text_lower = text.lower()
    hits = []
    for kw in FORBIDDEN_KEYWORDS:
        if kw in text_lower:
            hits.append("违禁词:" + kw)
    if ("全新" in text) and any(w in text for w in ("使用", "二手", "维修", "拆修", "换过")):
        hits.append("描述矛盾:成色存疑")
    if any(w in text_lower for w in ("仅线下", "不支持平台", "只面交", "不走平台")):
        hits.append("疑似诱导线下交易")
    return hits
