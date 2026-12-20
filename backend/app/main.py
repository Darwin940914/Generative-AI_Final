"""FastAPI 進入點。啟動：在 backend 資料夾執行 `uvicorn app.main:app --reload`"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import init_db
from .routers import chat, recipes, recognize, seasonings


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="冰箱剩食食譜小幫手 API", version="1.0.0", lifespan=lifespan)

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
    }
