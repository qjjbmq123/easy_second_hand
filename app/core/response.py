# -*- coding: utf-8 -*-
"""统一响应结构 {code, msg, data, trace_id}。"""
import uuid

from fastapi.responses import JSONResponse


def new_trace_id():
    return uuid.uuid4().hex[:16]


def ok(data=None, msg="success", trace_id=None):
    return {"code": 0, "msg": msg, "data": data, "trace_id": trace_id or new_trace_id()}


def fail(code, msg, data=None, trace_id=None):
    return {"code": code, "msg": msg, "data": data, "trace_id": trace_id or new_trace_id()}


def json_response(payload, status_code=200):
    return JSONResponse(status_code=status_code, content=payload)


def paged(total, page, page_size, list_data):
    return {"total": total, "page": page, "page_size": page_size, "list": list_data}
