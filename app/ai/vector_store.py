# -*- coding: utf-8 -*-
"""向量存储：FAISS(IndexFlatIP) 优先，缺失时纯 Python 暴力检索兜底。
向量下标 == kb_slice.faiss_index_pos；索引文件原子替换，重建期间旧索引不中断。"""
import json

from app import config

try:
    import faiss  # faiss-cpu
    _HAS_FAISS = True
except Exception:  # pragma: no cover
    faiss = None
    _HAS_FAISS = False


class VectorStore:
    def __init__(self):
        self.vectors = []          # list[list[float]] 内存态
        self.dim = config.EMBED_DIM
        self._faiss = None
        self.last_build_time = ""

    def load(self):
        if config.FAISS_FALLBACK_PATH.exists():
            try:
                data = json.loads(config.FAISS_FALLBACK_PATH.read_text(encoding="utf-8"))
                self.vectors = data.get("vectors", [])
                self.dim = int(data.get("dim", config.EMBED_DIM))
                self.last_build_time = data.get("build_time", "")
            except Exception:
                self.vectors = []
        self._build_faiss()

    def _build_faiss(self):
        self._faiss = None
        if _HAS_FAISS and self.vectors:
            try:
                import numpy as np
                index = faiss.IndexFlatIP(self.dim)
                index.add(np.asarray(self.vectors, dtype="float32"))
                self._faiss = index
            except Exception:
                self._faiss = None

    def size(self):
        return len(self.vectors)

    def add(self, vectors):
        self.vectors.extend(vectors)

    def clear(self):
        self.vectors = []
        self._faiss = None

    def search(self, vec, top_k):
        """返回 [(pos, score)]，按相似度降序。"""
        if not self.vectors:
            return []
        top_k = max(1, min(int(top_k), len(self.vectors)))
        if self._faiss is not None:
            try:
                import numpy as np
                q = np.asarray([vec], dtype="float32")
                scores, idxs = self._faiss.search(q, top_k)
                out = []
                for s, i in zip(scores[0], idxs[0]):
                    if int(i) >= 0:
                        out.append((int(i), float(s)))
                return out
            except Exception:
                pass
        scored = []
        for i, v in enumerate(self.vectors):
            score = sum(a * b for a, b in zip(v, vec))
            scored.append((i, score))
        scored.sort(key=lambda x: -x[1])
        return scored[:top_k]

    def persist(self):
        """JSON 兜底文件 + FAISS 二进制，均原子替换。"""
        config.FAISS_DIR.mkdir(parents=True, exist_ok=True)
        payload = {"dim": self.dim, "vectors": self.vectors, "build_time": self.last_build_time}
        tmp = config.FAISS_FALLBACK_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(config.FAISS_FALLBACK_PATH)
        if _HAS_FAISS and self.vectors:
            try:
                import numpy as np
                index = faiss.IndexFlatIP(self.dim)
                index.add(np.asarray(self.vectors, dtype="float32"))
                faiss.write_index(index, str(config.FAISS_TEMP_INDEX_PATH))
                config.FAISS_TEMP_INDEX_PATH.replace(config.FAISS_INDEX_PATH)
                self._faiss = index
            except Exception:
                pass
