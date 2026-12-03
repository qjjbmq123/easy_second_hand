# -*- coding: utf-8 -*-
"""商品类目接口。"""
from fastapi import APIRouter

from app import catalog
from app.core.response import ok
from app.db import database as db

router = APIRouter(prefix="/api/v1", tags=["category"])


@router.get("/category/list")
def category_list():
    rows = db.query_all(
        "SELECT id, name, parent_id, sort FROM category WHERE is_deleted=0 ORDER BY sort, id")
    return ok(rows)


@router.get("/category/brands")
def category_brands(category_id: int):
    """某类目下的品牌列表。"""
    return ok(catalog.brands_of(category_id))


@router.get("/category/models")
def category_models(category_id: int, brand: str):
    """某类目 + 品牌下的型号列表。"""
    return ok(catalog.models_of(category_id, brand))
