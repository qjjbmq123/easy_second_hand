# -*- coding: utf-8 -*-
"""离线模拟 AI：无密钥时的降级生成器（规则/模板），保证全流程可演示。"""
import re

from app.models.constants import (
    INTENT_DISPUTE_SUMMARY, INTENT_ESTIMATE_PRICE, INTENT_GEN_CONTENT,
    INTENT_OTHER_REJECT, INTENT_SHOP_GUIDE,
)


def route_intent(text):
    """意图路由链（模拟）：规则关键词优先 + 置信度。"""
    t = (text or "")
    if any(k in t for k in ("估价", "多少钱", "值多少", "行情", "价格参考", "划算", "能卖")):
        return INTENT_ESTIMATE_PRICE, 0.95
    if any(k in t for k in ("文案", "标题", "描述", "卖点", "帮我写", "生成")):
        return INTENT_GEN_CONTENT, 0.90
    if any(k in t for k in ("纠纷", "投诉", "退款", "举报", "举证", "摘要", "扯皮")):
        return INTENT_DISPUTE_SUMMARY, 0.90
    if any(k in t for k in ("推荐", "买什么", "预算", "求购", "有没有", "通病", "避坑", "验机", "想要")):
        return INTENT_SHOP_GUIDE, 0.85
    return INTENT_OTHER_REJECT, 0.30


def gen_content(user_input, parse_content, category_name=""):
    """商品文案生成（模拟）。"""
    base = (user_input or "").strip()
    extra = (parse_content or "").strip()
    if base:
        title = base[:26]
    else:
        title = (category_name or "闲置") + "好物转让"
    desc = base
    if extra:
        desc = (desc + "\n\n【附件解析摘要】" + extra[:200]).strip()
    if not desc:
        desc = "个人闲置转让，成色与细节如图，欢迎咨询。"
    tags = []
    if "全新" in base:
        tags.append("全新闲置")
    if "9成" in base or "九成" in base or "95新" in base:
        tags.append("成色好")
    if "无修" in base or "无拆" in base:
        tags.append("无拆无修")
    if category_name:
        tags.append(category_name)
    tags = (tags + ["闲置转让", "个人自用"])[:4]
    return {"title": title, "description": desc, "tags": tags}


def _guess_site(url, title=""):
    t = ((url or "") + " " + (title or "")).lower()
    if "goofish" in t or "闲鱼" in t or "taobao" in t or "淘宝" in t:
        return "闲鱼"
    if "zhuanzhuan" in t or "转转" in t:
        return "转转"
    if "jd.com" in t or "京东" in t or "拍拍" in t:
        return "京东拍拍"
    if "ebay" in t:
        return "eBay"
    if "zol" in t:
        return "中关村"
    if "suning" in t or "苏宁" in t:
        return "苏宁"
    return "网络参考"


def _extract_prices(text):
    """从搜索摘要里提取价格（¥123 / 123元）。"""
    prices = []
    for m in re.finditer(r'[¥￥]\s*(\d{2,6}(?:\.\d{1,2})?)|(\d{2,6}(?:\.\d{1,2})?)\s*元', text or ''):
        prices.append(float(m.group(1) or m.group(2)))
    return prices


def estimate_price(goods_name, declared_price, similar_goods, market_hits):
    """行情估价（模拟）：优先对比闲鱼/转转/京东等网站行情，平台相似与申报价作补充。"""
    name = goods_name or "该商品"
    basis = []
    ref_prices = []
    hit_count = 0
    # 1) 外部网站行情（真实检索结果，含 url / 标题 / 摘要）
    for hit in (market_hits or []):
        hit_count += 1
        site = hit.get("site_hint") or _guess_site(
            hit.get("url", ""), (hit.get("title") or "") + " " + (hit.get("content") or ""))
        ps = _extract_prices((hit.get("title") or "") + " " + (hit.get("content") or ""))
        if ps:
            p = float(ps[0])
            ref_prices.append(p)
            basis.append("%s参考价约 ¥%.0f（%s）" % (site, p, (hit.get("title") or "")[:16]))
    # 2) 平台内相似商品（补充参考）
    for g in (similar_goods or []):
        p = g.get("price")
        if p:
            ref_prices.append(float(p))
            basis.append("平台相似「%s」¥%s" % ((g.get("title") or "")[:16], p))
    # 3) 无价格时：模拟多站对比（明确标注）
    if not ref_prices and declared_price and float(declared_price) > 0:
        if hit_count:
            basis.append("已联网检索但未提取到明确报价，以下为模拟对比")
        base = float(declared_price)
        for site, ratio in (("闲鱼", 0.88), ("转转", 0.95), ("京东拍拍", 1.05)):
            p = round(base * ratio)
            ref_prices.append(p)
            basis.append("%s（模拟）约 ¥%.0f" % (site, p))
    if ref_prices:
        lo, hi = min(ref_prices), max(ref_prices)
        if len(ref_prices) == 1:
            min_p, max_p = round(lo * 0.85), round(lo * 1.15)
        else:
            min_p, max_p = round(lo * 0.95), round(hi * 1.05)
    else:
        min_p, max_p = 100, 500
        basis.append("暂未检索到其他网站同款报价，建议补充型号")
    warning = "本估价为 AI 辅助参考区间（联网对比闲鱼/转转/京东等平台行情），价格为搜索摘要提取，可能含新机价/原价，仅供参考，不构成定价依据。"
    return {"goods_name": name, "min_price": min_p, "max_price": max_p,
            "basis": basis, "warning": warning}


def guide_chat(question, goods_list, tips=""):
    """导购问答（模拟）：基于向量召回的商品 + 风险提示。"""
    if not goods_list:
        return ("暂未找到匹配的在售商品。建议换关键词重试（例如型号、预算区间）。\n"
                "提示：可参考平台验机建议，重点核对成色、维修史与购买凭证。")
    lines = ["根据你的需求，为你匹配以下在售商品："]
    for g in goods_list[:5]:
        lines.append("· %s — ¥%s（%s）" % (
            g.get("title") or "未命名", g.get("price") or "面议",
            g.get("condition_desc") or "成色待询"))
    lines.append("\n购买风险提示：请通过平台聊天确认细节，谨防脱离平台交易，收货建议录制开箱视频。")
    if tips:
        lines.append("参考提示：" + str(tips)[:200])
    return "\n".join(lines)


def dispute_summary(description, chat_log_text, evidence_text):
    """纠纷摘要（模拟）：结构化整理，禁止判责。"""
    lines = [
        "【AI 纠纷摘要 · 仅供客服参考】",
        "一、争议焦点：" + (description or "（用户未详细描述）"),
        "二、时间线：",
        "　1. 用户提交工单并上传举证材料；",
        "　2. 客服介入，待核实聊天记录与凭证。",
    ]
    if chat_log_text:
        lines.append("三、聊天记录要点：" + chat_log_text[:150].replace("\n", " "))
    if evidence_text:
        lines.append("四、举证材料摘要：" + evidence_text[:150].replace("\n", " "))
    lines.append("五、双方诉求：以用户描述为准，详见原始工单。")
    lines.append("（本摘要由 AI 整理，不构成判责结论，最终以人工核实为准。）")
    return "\n".join(lines)


def chat_assist(scene, user_input):
    """聊天 AI 辅助话术（模拟）。"""
    if scene == "ask":
        return "您好，请问这个商品还在吗？能否提供更多细节照片和购买凭证？"
    if scene == "reply":
        return "商品还在的，成色如描述所示，可以平台内详聊，支持当面验货。"
    return "关于这个商品，建议通过平台聊天确认成色、购买凭证与保修情况。"
