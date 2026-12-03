# -*- coding: utf-8 -*-
"""MCP 工具实现（与业务解耦，可独立测试/替换）。被 Agent 编排层通过 app/ai/tools.py 调用并记录日志。"""
from app import config
from app.core import security
from app.models.constants import SourceType
from app.services import kb_service, quota_service


def kb_retrieve_tool(query, top_k=None, filter_meta=None):
    """商品/规则向量检索。"""
    top_k = top_k or config.KB_TOP_K
    source_type = (filter_meta or {}).get("source_type")
    slices = kb_service.search(query, top_k, source_type=source_type)
    return [{
        "source_type": s["source_type"], "source_id": s["source_id"],
        "page_no": s.get("page_no"), "content": s["content"],
        "similarity": round(s.get("similarity", 0), 4),
    } for s in slices]


def mineru_parse_pdf_tool(file_path):
    """PDF 文档解析（MinerU -> pypdf 兜底）。"""
    text = kb_service.parse_pdf(file_path)
    if not text:
        return {"success": False, "parse_result": [], "error_msg": "解析结果为空"}
    return {"success": True, "parse_result": [{"page": 1, "text": text[:2000]}], "error_msg": ""}


def market_search_tool(goods_name):
    """全网行情检索（Tavily），无 Key 返回空。"""
    from app.ai import llm
    return {"success": True, "search_result": llm.market_search(goods_name)}


def risk_detect_text_tool(text):
    """交易风险话术检测。"""
    flag, tags = security.detect_risk(text)
    return {"risk_flag": flag, "risk_tags": [t for t in tags.split(",") if t]}


def dispute_parse_evidence_tool(chat_log_text, evidence_file_path_list=None):
    """纠纷举证材料解析。"""
    evidence_parse_list = []
    for fp in (evidence_file_path_list or []):
        txt = ""
        try:
            txt = kb_service.parse_pdf(fp)
        except Exception:
            txt = ""
        evidence_parse_list.append({"file_path": fp, "text": (txt or "")[:2000]})
    return {"chat_text": chat_log_text or "", "evidence_parse_list": evidence_parse_list}


def rule_retrieve_tool(query, top_k=None):
    """平台交易规则检索。"""
    top_k = top_k or config.KB_TOP_K
    slices = kb_service.search(query, top_k, source_type=SourceType.RULE_DOC)
    return [{"content": s["content"], "similarity": round(s.get("similarity", 0), 4)} for s in slices]


def usage_stat_query_tool(user_id):
    """用户 AI 配额查询。"""
    q = quota_service.get_quota(user_id)
    return {"gen_content_count": q["gen_content_count"], "estimate_count": q["estimate_count"]}
