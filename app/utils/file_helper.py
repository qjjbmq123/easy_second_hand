# -*- coding: utf-8 -*-
"""文件上传工具：校验类型/大小、服务端重命名、防路径穿越。"""
import uuid
from pathlib import Path

from app import config
from app.core.exceptions import BizException


def _save(file_obj, subdir, allowed_ext, max_mb):
    filename = file_obj.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in allowed_ext:
        raise BizException("不支持的文件类型: " + ext, 400)
    data = file_obj.file.read()
    if len(data) > max_mb * 1024 * 1024:
        raise BizException("文件超过 %dMB 限制" % max_mb, 400)
    new_name = uuid.uuid4().hex + ext  # 服务端重命名，防路径穿越
    abs_dir = config.UPLOAD_DIR / subdir
    abs_dir.mkdir(parents=True, exist_ok=True)
    (abs_dir / new_name).write_bytes(data)
    rel = Path("upload") / subdir / new_name
    return "/" + str(rel).replace("\\", "/")


def save_image(file_obj):
    return _save(file_obj, "img", config.ALLOWED_IMAGE_EXT, config.MAX_IMAGE_MB)


def save_pdf(file_obj):
    return _save(file_obj, "pdf", config.ALLOWED_PDF_EXT, config.MAX_PDF_MB)


def save_evidence(file_obj):
    ext = Path(file_obj.filename or "").suffix.lower()
    if ext in config.ALLOWED_IMAGE_EXT:
        return _save(file_obj, "evidence", config.ALLOWED_IMAGE_EXT, config.MAX_IMAGE_MB)
    if ext in config.ALLOWED_PDF_EXT:
        return _save(file_obj, "evidence", config.ALLOWED_PDF_EXT, config.MAX_PDF_MB)
    raise BizException("举证附件仅支持图片或 PDF", 400)


def abs_path(rel_path):
    """相对路径 -> 磁盘绝对路径。"""
    if not rel_path:
        return rel_path
    if rel_path.startswith("/upload/"):
        return str(Path(config.DATA_ROOT) / rel_path.lstrip("/"))
    if rel_path.startswith("/static/"):
        return str(Path(config.BASE_DIR) / rel_path.lstrip("/"))
    return rel_path
