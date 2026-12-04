# -*- coding: utf-8 -*-
"""FastAPI 应用入口。"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.api import (
    ad, admin_address, admin_goods, admin_kb, admin_system, admin_user, admin_version,
    admin_workorder, agent, auth, category, chat, goods, merchant, order, user, workorder,
)
from app.core.exceptions import BizException
from app.core.response import fail, json_response
from app.db import database as db
from app.db import seed

app = FastAPI(title="悠闲二手流转平台 EasySecondHand", version="1.0.0")


@app.middleware("http")
async def add_no_cache(request: Request, call_next):
    """静态资源与页面禁用缓存，确保前端改动即时生效。"""
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/static/") or path in ("/", "/admin", "/login"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

for r in (
    ad.router, auth.router, user.router, category.router, goods.router,
    admin_goods.router, admin_kb.router, chat.router, order.router,
    workorder.router, admin_workorder.router, agent.router, merchant.router,
    admin_system.router, admin_user.router, admin_version.router, admin_address.router,
):
    app.include_router(r)

app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "static")), name="static")
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/upload", StaticFiles(directory=str(config.UPLOAD_DIR)), name="upload")


@app.exception_handler(BizException)
async def biz_handler(request: Request, exc: BizException):
    status = exc.code if exc.code in (400, 401, 403, 404, 500) else 200
    return json_response(fail(exc.code, exc.msg), status_code=status)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return json_response(fail(400, "参数错误"), status_code=400)


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    return json_response(fail(500, "服务内部异常"), status_code=500)


@app.on_event("startup")
def startup():
    db.init_db()
    seed.seed_if_empty()


@app.get("/")
def index_page():
    return FileResponse(str(config.BASE_DIR / "static" / "index.html"))


@app.get("/admin")
def admin_page():
    return FileResponse(str(config.BASE_DIR / "static" / "admin.html"))


@app.get("/login")
def login_page():
    return FileResponse(str(config.BASE_DIR / "static" / "login.html"))
