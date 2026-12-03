# -*- coding: utf-8 -*-
"""大模型与联网检索网关：真实模式直连 DashScope / Ollama（OpenAI 兼容），失败返回空/空表，由上层降级。"""
import re

from app import config

try:
    import requests
except Exception:  # pragma: no cover
    requests = None


def estimate_tokens(text):
    return max(1, len((text or "")) // 2)


def _post_json(url, payload, headers=None, timeout=60):
    if requests is None:
        raise RuntimeError("requests 未安装")
    r = requests.post(url, json=payload, headers=headers or {}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def chat(prompt, system=None):
    """调用大模型；不可用时返回空串，调用方降级到模拟生成。"""
    if config.AI_MODE != "real":
        return ""
    try:
        if config.LLM_PROVIDER == "ollama":
            return _chat_ollama(prompt, system)
        return _chat_dashscope(prompt, system)
    except Exception:
        return ""


def _chat_dashscope(prompt, system=None):
    if not config.DASHSCOPE_API_KEY:
        return ""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    data = _post_json(
        config.DASHSCOPE_BASE_URL.rstrip("/") + "/chat/completions",
        {"model": config.DASHSCOPE_MODEL, "messages": messages, "temperature": 0.7},
        {"Authorization": "Bearer " + config.DASHSCOPE_API_KEY, "Content-Type": "application/json"},
    )
    return data["choices"][0]["message"]["content"]


def _chat_ollama(prompt, system=None):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    data = _post_json(
        config.OLLAMA_BASE_URL.rstrip("/") + "/api/chat",
        {"model": config.OLLAMA_MODEL, "messages": messages, "stream": False},
    )
    return data.get("message", {}).get("content", "")


def dashscope_embed(texts):
    """DashScope 向量（OpenAI 兼容 embeddings 端点）。"""
    if not config.DASHSCOPE_API_KEY or requests is None:
        raise RuntimeError("dashscope 未配置")
    data = _post_json(
        config.DASHSCOPE_BASE_URL.rstrip("/") + "/embeddings",
        {"model": config.DASHSCOPE_EMBED_MODEL, "input": list(texts)},
        {"Authorization": "Bearer " + config.DASHSCOPE_API_KEY, "Content-Type": "application/json"},
    )
    items = sorted(data["data"], key=lambda x: x["index"])
    return [it["embedding"] for it in items]


def market_search(goods_name):
    """多站行情检索：Tavily(有 Key) > 百度(无 Key 真实抓取) > 空列表。"""
    if config.TAVILY_API_KEY and requests:
        return _tavily_search(goods_name)
    if requests:
        return _baidu_search(goods_name)
    return []


def _tavily_search(goods_name):
    queries = [
        goods_name + " 闲鱼 二手 价格",
        goods_name + " 转转 二手 价格",
        goods_name + " 京东 二手 价格",
    ]
    out = []
    for q in queries:
        try:
            data = _post_json(
                "https://api.tavily.com/search",
                {"api_key": config.TAVILY_API_KEY, "query": q, "max_results": 3},
            )
            for r in data.get("results", []):
                out.append({"title": r.get("title", ""), "url": r.get("url", ""),
                            "content": (r.get("content") or "")[:300]})
        except Exception:
            continue
    return out


_BAIDU_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def _baidu_search(goods_name):
    """无 Key 兜底：真实请求百度网页搜索，抓取结果标题/链接/摘要。"""
    queries = [goods_name + " 闲鱼 二手 价格", goods_name + " 二手 多少钱"]
    out = []
    for q in queries:
        try:
            r = requests.get("https://www.baidu.com/s", params={"wd": q},
                             headers={"User-Agent": _BAIDU_UA}, timeout=10)
            r.encoding = "utf-8"
            out += _parse_baidu(r.text)
        except Exception:
            continue
    seen, uniq = set(), []
    for it in out:
        if it["url"] not in seen:
            seen.add(it["url"])
            uniq.append(it)
    return uniq[:12]


def _parse_baidu(html):
    results = []
    for m in re.finditer(r'<a[^>]+href="(http://www\.baidu\.com/link\?url=[^"]+)"[^>]*>(.*?)</a>', html, re.S):
        title = re.sub(r'<[^>]+>', '', m.group(2)).strip()
        if not title or len(title) < 4:
            continue
        tail = html[m.end():m.end() + 600]
        snippet = re.sub(r'<[^>]+>', ' ', tail)
        snippet = re.sub(r'\s+', ' ', snippet).strip()[:300]
        site_hint = ""
        for pat, name in (("goofish", "闲鱼"), ("zhuanzhuan", "转转"), ("jd.com", "京东拍拍"),
                          ("taobao", "淘宝"), ("suning", "苏宁"), ("zol", "中关村")):
            if pat in (title + " " + snippet).lower():
                site_hint = name
                break
        results.append({"title": title, "url": m.group(1), "content": snippet, "site_hint": site_hint})
    return results
