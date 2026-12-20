"""FastAPI 進入點。
本機開發：在 backend 資料夾執行 `uvicorn app.main:app --reload`
部署：前端先 build 成 frontend/dist，這裡會一起提供網頁，整個 App 只要一個服務。"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import init_db
from .routers import chat, recipes, recognize, seasonings
from .security import require_password


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="冰箱剩食食譜小幫手 API", version="1.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (seasonings, recognize, recipes, chat):
    app.include_router(r.router, prefix="/api")


@app.get("/api/health", tags=["系統"])
def health():
    return {
        "status": "ok",
        "models": {
            "recognize": settings.model_recognize,
            "recipe": settings.model_recipe,
            "chat": settings.model_chat,
        },
        "api_key_set": bool(settings.gemini_api_key),
        "password_required": bool(settings.app_password),
    }


@app.post("/api/auth/check", tags=["系統"], dependencies=[Depends(require_password)])
def check_password():
    """前端用來確認輸入的密碼對不對。"""
    return {"ok": True}


# 一定要放在最後：API 路由先比對，其他網址才交給前端網頁
if settings.static_dir.is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="web")
