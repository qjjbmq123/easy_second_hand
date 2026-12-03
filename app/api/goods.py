# -*- coding: utf-8 -*-
"""商品管理接口（C 端）。"""
from fastapi import APIRouter, BackgroundTasks, Depends, Request

from app.core import auth as auth_core
from app.core.exceptions import BizException
from app.core.response import ok
from app.services import goods_service

router = APIRouter(prefix="/api/v1", tags=["goods"])


def _parse_form(form):
    fields = {}
    for k in ("category_id", "title", "price", "condition_desc", "trade_type",
              "description", "brand", "model"):
        fields[k] = form.get(k)
    return fields


@router.post("/goods/draft")
async def draft(request: Request, current_user=Depends(auth_core.get_current_user)):
    """保存草稿：不触发解析、不触发 AI 预审。"""
    form = await request.form()
    result = goods_service.save_draft(
        current_user["user_id"], _parse_form(form),
        form.getlist("images"), form.getlist("pdf_files"))
    return ok(result, "草稿已保存")


@router.put("/goods/draft/{goods_id}")
async def update_draft(goods_id: int, request: Request,
                       current_user=Depends(auth_core.get_current_user)):
    """保存已有草稿（仅 DRAFT 状态）。"""
    form = await request.form()
    result = goods_service.update_draft(
        current_user["user_id"], goods_id, _parse_form(form),
        form.getlist("images"), form.getlist("pdf_files"))
    return ok(result, "草稿已保存")


@router.post("/goods/submit")
async def submit(request: Request, background_tasks: BackgroundTasks,
                 current_user=Depends(auth_core.get_current_user)):
    """提交发布：转待预审，后台异步解析 PDF + AI 预审。"""
    form = await request.form()
    goods_id = int(form.get("goods_id") or 0)
    if goods_id <= 0:
        raise BizException("goods_id 必传", 400)
    result = goods_service.submit_goods(
        current_user["user_id"], goods_id, _parse_form(form),
        form.getlist("images"), form.getlist("pdf_files"))
    background_tasks.add_task(goods_service.background_parse_and_preaudit, goods_id)
    return ok(result, "已提交发布，等待审核")


@router.get("/goods/list")
def list_goods(category_id: int = None, keyword: str = None, min_price: float = None,
               max_price: float = None, free_shipping: int = None, condition_level: int = None,
               sort: str = None, page: int = 1, page_size: int = 10):
    return ok(goods_service.list_goods(category_id, keyword, min_price, max_price,
                                       free_shipping, condition_level, sort, page, page_size))


@router.get("/goods/detail/{goods_id}")
def detail(goods_id: int, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.detail(goods_id, viewer_user_id=current_user["user_id"],
                                   viewer_role=current_user["role"]))


@router.put("/goods/off_shelf/{goods_id}")
def off_shelf(goods_id: int, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.off_shelf(current_user["user_id"], goods_id))


@router.get("/goods/mine")
def my_goods(page: int = 1, page_size: int = 10, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.my_goods(current_user["user_id"], page, page_size))


@router.get("/goods/related/{goods_id}")
def related(goods_id: int, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.related_goods(goods_id))


@router.get("/shop/{user_id}")
def shop(user_id: int):
    return ok(goods_service.shop_info(user_id))


@router.get("/goods/recommend")
def recommend(page: int = 1, page_size: int = 8,
              current_user=Depends(auth_core.get_optional_user)):
    user_id = current_user["user_id"] if current_user else None
    return ok(goods_service.recommend(user_id, page, page_size))


@router.post("/favorite/add")
def favorite_add(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.favorite_add(current_user["user_id"], int(body.get("goods_id") or 0)))


@router.post("/favorite/remove")
def favorite_remove(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.favorite_remove(current_user["user_id"], int(body.get("goods_id") or 0)))


@router.get("/favorite/list")
def favorite_list(page: int = 1, page_size: int = 20, current_user=Depends(auth_core.get_current_user)):
    return ok(goods_service.favorite_list(current_user["user_id"], page, page_size))
