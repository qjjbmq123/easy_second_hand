# -*- coding: utf-8 -*-
"""智能体编排层：意图路由 + 4 条业务链，复刻 LangChain LCEL/RunnableBranch 语义（不使用 LangGraph）。
对外输出 SSE 事件：meta / thinking / tool_result / delta / done / error。"""
import json
import re
import time
import uuid

from app import config
from app.ai import llm, mock_ai
from app.ai import tools as ai_tools
from app.core.exceptions import QuotaException
from app.db import database as db
from app.models.constants import (
    AiMode, GoodsStatus, INTENT_OTHER_REJECT, SourceType, UserRole,
)
from app.services import goods_service, kb_service, quota_service, user_ai_service

SSE_EVENTS = ("meta", "thinking", "tool_result", "delta", "done", "error")


def _sse(event, data):
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return "event:%s\ndata:%s\n\n" % (event, payload)


def _chunks(text, size=32):
    text = text or ""
    for i in range(0, len(text), size):
        yield text[i:i + size]


def _user_cfg(user_id):
    try:
        return user_ai_service.resolve(user_id)
    except Exception:
        return {}


def _model_name(user_cfg=None):
    cfg = user_cfg or {}
    if cfg.get("model"):
        return cfg["model"]
    if config.AI_MODE != "real":
        return "mock-ai"
    return config.DASHSCOPE_MODEL if config.LLM_PROVIDER == "dashscope" else config.OLLAMA_MODEL


def _log_ai(trace_id, user_id, chain_name, input_text, output_text, status=0, model=None):
    db.execute(
        "INSERT INTO ai_call_log(trace_id, user_id, chain_name, model_name, input_tokens,"
        " output_tokens, status) VALUES(?,?,?,?,?,?,?)",
        (trace_id, user_id, chain_name, model or _model_name(), llm.estimate_tokens(input_text),
         llm.estimate_tokens(output_text), status))


def _parse_json_obj(raw):
    raw = (raw or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None


def _load_session(session_id, user_id):
    if session_id:
        row = db.query_one("SELECT message_json FROM agent_session WHERE session_id=? AND user_id=?",
                           (session_id, user_id))
        if row:
            try:
                return json.loads(row["message_json"])
            except Exception:
                return []
    return []


def _save_session(session_id, user_id, messages):
    db.execute(
        "INSERT INTO agent_session(session_id, user_id, message_json) VALUES(?,?,?)"
        " ON CONFLICT(session_id) DO UPDATE SET message_json=excluded.message_json",
        (session_id, user_id, json.dumps(messages[-12:], ensure_ascii=False)))


def _intent_to_mode(intent):
    from app.models.constants import (
        INTENT_DISPUTE_SUMMARY, INTENT_ESTIMATE_PRICE, INTENT_GEN_CONTENT, INTENT_SHOP_GUIDE)
    return {
        INTENT_GEN_CONTENT: AiMode.GEN_CONTENT,
        INTENT_ESTIMATE_PRICE: AiMode.ESTIMATE_PRICE,
        INTENT_SHOP_GUIDE: AiMode.GUIDE_CHAT,
        INTENT_DISPUTE_SUMMARY: AiMode.DISPUTE_SUMMARY,
    }.get(intent, AiMode.GUIDE_CHAT)


def _goods_parse_text(goods_id):
    try:
        atts = db.query_all(
            "SELECT parse_result_json FROM goods_attachment WHERE goods_id=? AND is_deleted=0 AND parse_status=2",
            (goods_id,))
        texts = []
        for a in atts:
            try:
                texts.append(json.loads(a["parse_result_json"] or "{}").get("text", ""))
            except Exception:
                pass
        return "\n".join(texts)
    except Exception:
        return ""


def _similar_goods(name, top_k=None):
    top_k = top_k or config.KB_TOP_K
    try:
        slices = kb_service.search(name, top_k=top_k, source_type=SourceType.GOODS_ATTACH)
        att_ids = list({s["source_id"] for s in slices})
        if not att_ids:
            return []
        rows = db.query_all(
            "SELECT DISTINCT g.id, g.title, g.price, g.condition_desc FROM goods g"
            " JOIN goods_attachment a ON a.goods_id=g.id"
            " WHERE a.id IN (%s) AND g.status=?" % ",".join("?" * len(att_ids)),
            tuple(att_ids + [GoodsStatus.ON_SHELF]))
        return rows
    except Exception:
        return []


def _extract_prices(text):
    """从文本中提取价格数字（¥ 符号或 xx元）。"""
    prices = []
    for m in re.finditer(r'[¥￥]\s*([\d,]+(?:\.\d+)?)', text or ""):
        try:
            prices.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    for m in re.finditer(r'(\d{2,7}(?:\.\d+)?)\s*元', text or ""):
        try:
            prices.append(float(m.group(1)))
        except ValueError:
            pass
    return prices


def _build_sources(similar, hits):
    """构造各来源价格区间：本平台/闲鱼/转转/京东，缺失的 found=False。"""
    sources = []
    p_prices = [float(g["price"]) for g in (similar or []) if g.get("price")]
    sources.append({"name": "本平台", "found": bool(p_prices),
                    "min": min(p_prices) if p_prices else None,
                    "max": max(p_prices) if p_prices else None})
    for site in ("闲鱼", "转转", "京东"):
        prices = []
        for h in (hits or []):
            text = (h.get("title") or "") + " " + (h.get("content") or "") + " " + (h.get("site_hint") or "")
            if site in text:
                prices += _extract_prices(text)
        if prices:
            sources.append({"name": site, "found": True, "min": min(prices), "max": max(prices)})
        else:
            sources.append({"name": site, "found": False, "min": None, "max": None})
    return sources


def _run_gen_content(user_id, trace_id, user_input, extra, messages):
    yield _sse("thinking", {"step": "正在读取商品信息与附件解析结果"})
    quota_service.check_and_consume(user_id, "gen_content")
    goods_id = (extra or {}).get("goods_id")
    g, parse_content, category_name = None, "", ""
    if goods_id:
        try:
            g = goods_service.detail(goods_id, viewer_role=0, count_view=False)
        except Exception:
            g = None
        parse_content = _goods_parse_text(goods_id)
        if g:
            cat = db.query_one("SELECT name FROM category WHERE id=?", (g["category_id"],))
            category_name = cat["name"] if cat else ""
    result = None
    ucfg = _user_cfg(user_id)
    if llm.is_real_available(ucfg):
        prompt = ("请基于用户输入和附件解析内容生成二手商品文案，只输出 JSON："
                  "{\"title\":\"标题\",\"description\":\"描述\",\"tags\":[\"标签\"]}，禁止编造参数。\n"
                  "用户输入：%s\n附件解析内容：%s" % (user_input, parse_content[:1000]))
        raw = llm.chat(prompt, system="你是二手商品文案助手。", user_cfg=ucfg)
        if raw:
            result = _parse_json_obj(raw)
    if result is None:
        result = mock_ai.gen_content(user_input, parse_content, category_name)
    yield _sse("tool_result", {"tool_name": "gen_content_chain", "result": result})
    _log_ai(trace_id, user_id, "goods_content_chain", user_input,
            json.dumps(result, ensure_ascii=False), model=_model_name(ucfg))
    messages.append({"role": "assistant", "content": "已生成文案：" + (result.get("title") or "")})
    for ch in _chunks(json.dumps(result, ensure_ascii=False)):
        yield _sse("delta", {"content": ch})
        time.sleep(0.02)
    yield _sse("done", {})


def _run_estimate(user_id, trace_id, user_input, extra, messages):
    yield _sse("thinking", {"step": "正在对比闲鱼/转转/京东等网站行情"})
    quota_service.check_and_consume(user_id, "estimate_price")
    goods_id = (extra or {}).get("goods_id")
    goods_name = user_input or ""
    declared_price = None
    if goods_id:
        try:
            g = goods_service.detail(goods_id, viewer_role=0, count_view=False)
            goods_name = g["title"] or user_input
            declared_price = g["price"]
        except Exception:
            pass
    similar = _similar_goods(goods_name)
    yield _sse("tool_result", {"tool_name": "kb_retrieve_tool", "result": {"count": len(similar)}})
    market = ai_tools.call_tool("market_search_tool", {"goods_name": goods_name}, user_id, trace_id)
    hits = (market or {}).get("search_result", [])
    yield _sse("tool_result", {"tool_name": "market_search_tool", "result": {"count": len(hits)}})
    result = None
    ucfg = _user_cfg(user_id)
    if llm.is_real_available(ucfg):
        prompt = ("你是二手商品估价助手。请对比闲鱼、转转、京东拍拍等多个二手网站的成交价，"
                  "输出 JSON：{\"min_price\":数字,\"max_price\":数字,\"basis\":[\"来源网站：参考价\"],\"warning\":\"免责声明\"}。\n"
                  "商品：%s\n平台内相似：%s\n各网站行情：%s" %
                  (goods_name, json.dumps([dict(r) for r in similar], ensure_ascii=False)[:800],
                   json.dumps(hits, ensure_ascii=False)[:1200]))
        raw = llm.chat(prompt, system="你只给参考区间，不构成定价依据。", user_cfg=ucfg)
        if raw:
            result = _parse_json_obj(raw)
    if result is None:
        result = mock_ai.estimate_price(goods_name, declared_price, similar, hits)
    if "warning" not in result:
        result["warning"] = "本估价为 AI 辅助参考区间，不构成定价依据。"
    result["sources"] = _build_sources(similar, hits)
    _log_ai(trace_id, user_id, "estimate_price_chain", user_input,
            json.dumps(result, ensure_ascii=False), model=_model_name(ucfg))
    messages.append({"role": "assistant", "content": "估价区间 ¥%s - ¥%s" %
                     (result.get("min_price"), result.get("max_price"))})
    for ch in _chunks(json.dumps(result, ensure_ascii=False)):
        yield _sse("delta", {"content": ch})
        time.sleep(0.02)
    yield _sse("done", {})


def _run_guide(user_id, trace_id, user_input, extra, messages):
    yield _sse("thinking", {"step": "正在检索平台商品库与规则知识库"})
    ids = goods_service.search_goods_ids(user_input, top=10)
    goods_list = []
    if ids:
        rows = db.query_all(
            "SELECT id, title, price, condition_desc FROM goods WHERE id IN (%s) AND status=?"
            % ",".join("?" * len(ids)), tuple(ids + [GoodsStatus.ON_SHELF]))
        goods_list = rows
    yield _sse("tool_result", {"tool_name": "kb_retrieve_tool", "result": {"count": len(goods_list)}})
    rules = ai_tools.call_tool("rule_retrieve_tool", {"query": user_input}, user_id, trace_id)
    tips = (rules[0]["content"] if rules else "")
    result = ""
    ucfg = _user_cfg(user_id)
    if llm.is_real_available(ucfg):
        prompt = ("你是二手平台导购助手。根据检索到的在售商品与规则，输出导购建议，含风险提示，不做真伪鉴定。\n"
                  "用户问题：%s\n在售商品：%s\n规则参考：%s" %
                  (user_input, json.dumps([dict(r) for r in goods_list], ensure_ascii=False)[:1000], tips[:500]))
        result = llm.chat(prompt, system="你是导购助手。", user_cfg=ucfg)
    if not result:
        result = mock_ai.guide_chat(user_input, goods_list, tips)
    _log_ai(trace_id, user_id, "shopping_guide_chain", user_input, result, model=_model_name(ucfg))
    messages.append({"role": "assistant", "content": result[:100]})
    for ch in _chunks(result):
        yield _sse("delta", {"content": ch})
        time.sleep(0.02)
    yield _sse("done", {})


def _run_dispute(user_id, trace_id, user_input, extra, messages):
    yield _sse("thinking", {"step": "正在解析举证材料并生成结构化摘要"})
    wo_id = (extra or {}).get("workorder_id")
    if not wo_id:
        yield _sse("error", {"code": 400, "msg": "缺少 workorder_id 参数"})
        return
    u = db.query_one("SELECT role FROM user WHERE id=?", (user_id,))
    if not u or u["role"] < UserRole.CUSTOMER_SERVICE:
        yield _sse("error", {"code": 403, "msg": "纠纷摘要仅客服 / 管理员可用"})
        return
    from app.services import workorder_service
    summary = workorder_service.gen_ai_summary(int(wo_id), user_id, None)
    _log_ai(trace_id, user_id, "dispute_summary_chain", user_input, summary["ai_summary"])
    messages.append({"role": "assistant", "content": summary["ai_summary"][:100]})
    for ch in _chunks(summary["ai_summary"]):
        yield _sse("delta", {"content": ch})
        time.sleep(0.02)
    yield _sse("done", {})


def run_agent_stream(user_id, session_id, user_input, ai_mode, extra):
    """Agent 统一入口，产出 SSE 事件字符串。"""
    trace_id = uuid.uuid4().hex[:16]
    session_id = session_id or ("sess-" + uuid.uuid4().hex[:12])
    messages = _load_session(session_id, user_id)
    messages.append({"role": "user", "content": user_input})
    if isinstance(extra, str):
        try:
            extra = json.loads(extra)
        except Exception:
            extra = {}
    extra = extra or {}
    yield _sse("meta", {"session_id": session_id, "trace_id": trace_id})
    intent, confidence = mock_ai.route_intent(user_input)
    if not ai_mode or ai_mode == AiMode.AUTO:
        ai_mode = _intent_to_mode(intent)
    if ai_mode not in (AiMode.GEN_CONTENT, AiMode.ESTIMATE_PRICE, AiMode.GUIDE_CHAT, AiMode.DISPUTE_SUMMARY):
        yield _sse("error", {"code": 400, "msg": "未知的 ai_mode: %s" % ai_mode})
        return
    # 闲聊/越界且无法识别时澄清
    if intent == INTENT_OTHER_REJECT and ai_mode == AiMode.GUIDE_CHAT and confidence < 0.6:
        yield _sse("delta", {"content": "没太理解你的需求，请告诉我商品型号、预算或想要的品类，我再帮你找。"})
        yield _sse("done", {})
        _save_session(session_id, user_id, messages)
        return
    try:
        if ai_mode == AiMode.GEN_CONTENT:
            inner = _run_gen_content(user_id, trace_id, user_input, extra, messages)
        elif ai_mode == AiMode.ESTIMATE_PRICE:
            inner = _run_estimate(user_id, trace_id, user_input, extra, messages)
        elif ai_mode == AiMode.GUIDE_CHAT:
            inner = _run_guide(user_id, trace_id, user_input, extra, messages)
        else:
            inner = _run_dispute(user_id, trace_id, user_input, extra, messages)
        for ev in inner:
            yield ev
    except QuotaException as e:
        yield _sse("error", {"code": 50005, "msg": e.msg})
    except Exception as e:
        yield _sse("error", {"code": 50001, "msg": "AI 处理异常: %s" % e})
    _save_session(session_id, user_id, messages)
