# -*- coding: utf-8 -*-
"""广告位接口。"""
from fastapi import APIRouter

from app.core.response import ok
from app.services import ad_service

router = APIRouter(prefix="/api/v1", tags=["ads"])


@router.get("/ads")
def ads():
    return ok(ad_service.get_ads())
