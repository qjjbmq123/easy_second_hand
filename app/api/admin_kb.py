# -*- coding: utf-8 -*-
"""知识库 & 向量库管理接口（仅管理员）。"""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import kb_service

router = APIRouter(prefix="/api/v1", tags=["admin-kb"])


@router.get("/admin/kb/index/status")
def index_status(current_user=Depends(auth_core.require_super_admin)):
    return ok(kb_service.index_status())


@router.post("/admin/kb/rebuild_index")
def rebuild(background_tasks: BackgroundTasks, current_user=Depends(auth_core.require_super_admin)):
    task_id = "t-" + uuid.uuid4().hex[:8]
    background_tasks.add_task(kb_service.rebuild_index)
    return ok({"task_id": task_id, "msg": "重建任务已提交"})
