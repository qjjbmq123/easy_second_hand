# -*- coding: utf-8 -*-
"""知识库与向量库服务：切片、向量入库、检索、索引重建、PDF 解析。"""
import json
import os
import re
from datetime import datetime

from app import config
from app.ai import embeddings, vector_store
from app.core.exceptions import ParseDocException
from app.db import database as db
from app.models.constants import SourceType
from app.utils.file_helper import abs_path

_store = vector_store.VectorStore()
_store.load()


def get_store():
    return _store


def _split_text(text, chunk_size=400, overlap=60):
    text = re.sub(r"\s+", " ", text or "")
    if not text.strip():
        return []
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        chunks.append(text[start:end])
        if end >= n:
            break
        start = end - overlap
    return chunks


def add_slices(source_type, source_id, page_no, text):
    """切片 + 入库 + 追加向量。返回切片数。"""
    chunks = _split_text(text)
    if not chunks:
        return 0
    store = get_store()
    vectors = embeddings.embed_texts(chunks)
    for i, ch in enumerate(chunks):
        pos = store.size()
        db.execute(
            "INSERT INTO kb_slice(source_type, source_id, page_no, content, faiss_index_pos)"
            " VALUES(?,?,?,?,?)",
            (source_type, source_id, page_no, ch, pos),
        )
        store.add([vectors[i]])
    return len(chunks)


def persist_index():
    store = get_store()
    store.last_build_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    store.persist()


def search(query, top_k=None, source_type=None, min_sim=None):
    store = get_store()
    if store.size() == 0:
        return []
    top_k = top_k or config.KB_TOP_K
    min_sim = min_sim if min_sim is not None else config.SIM_THRESHOLD
    vec = embeddings.embed_one(query)
    out = []
    for pos, score in store.search(vec, top_k):
        row = db.query_one("SELECT * FROM kb_slice WHERE faiss_index_pos=?", (pos,))
        if not row:
            continue
        if source_type is not None and row["source_type"] != source_type:
            continue
        if score < min_sim:
            continue
        row["similarity"] = score
        out.append(row)
    return out


def _load_attachment_text(att_id):
    att = db.query_one("SELECT parse_result_json FROM goods_attachment WHERE id=?", (att_id,))
    if not att:
        return ""
    try:
        data = json.loads(att["parse_result_json"] or "{}")
        return data.get("text", "")
    except Exception:
        return ""


def rebuild_index():
    """重建向量索引：清空后按规则文档 + 已解析附件重建，原子替换。"""
    store = get_store()
    store.clear()
    db.execute("DELETE FROM kb_slice")
    from app.db import seed as seed_mod
    for i, text in enumerate(seed_mod.PLATFORM_RULES):
        add_slices(SourceType.RULE_DOC, i + 1, None, text)
    attachments = db.query_all(
        "SELECT id FROM goods_attachment WHERE is_deleted=0 AND parse_status=2")
    for att in attachments:
        text = _load_attachment_text(att["id"])
        if text:
            add_slices(SourceType.GOODS_ATTACH, att["id"], None, text)
    persist_index()
    return index_status()


def index_status():
    store = get_store()
    return {
        "index_exist": store.size() > 0,
        "slice_total": store.size(),
        "last_build_time": store.last_build_time or "",
        "backend": "faiss" if store._faiss is not None else "fallback",
    }


def parse_pdf(rel_path):
    """解析 PDF：MinerU(有 Token+SDK) -> pypdf 兜底。返回全文文本。"""
    path = abs_path(rel_path)
    if not path or not os.path.exists(path):
        raise ParseDocException("文件不存在: " + str(rel_path))
    if config.MINERU_TOKEN:
        try:
            from app.ai import mineru_client
            text = mineru_client.parse(path)
            if text:
                return text
        except Exception:
            pass
    try:
        from pypdf import PdfReader
        reader = PdfReader(path)
        pages = [p.extract_text() or "" for p in reader.pages]
        return "\n".join(pages)
    except Exception as e:
        raise ParseDocException("PDF 解析失败: " + str(e))
