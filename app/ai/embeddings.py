# -*- coding: utf-8 -*-
"""文本向量化：真实模式走 DashScope Embedding，否则使用稳定的哈希向量（离线可用）。"""
import hashlib
import math

from app import config


def _hash_token(token, dim):
    d = hashlib.md5(token.encode("utf-8")).digest()
    idx = int.from_bytes(d[0:4], "big") % dim
    sign = 1.0 if d[4] % 2 == 0 else -1.0
    return idx, sign


def hash_embed(text, dim=None):
    """字符 n-gram 哈希向量（L2 归一化）。跨进程稳定，支持中文。"""
    dim = dim or config.EMBED_DIM
    t = (text or "").lower()
    vec = [0.0] * dim
    tokens = []
    for ch in t:
        if not ch.isspace():
            tokens.append(ch)
    for i in range(len(t) - 1):
        tokens.append(t[i:i + 2])
    if not tokens:
        tokens.append("<empty>")
    for tok in tokens:
        idx, sign = _hash_token(tok, dim)
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def embed_texts(texts):
    texts = list(texts)
    if config.AI_MODE == "real" and config.DASHSCOPE_API_KEY:
        try:
            from app.ai import llm
            return llm.dashscope_embed(texts)
        except Exception:
            pass
    return [hash_embed(t) for t in texts]


def embed_one(text):
    return embed_texts([text])[0]
