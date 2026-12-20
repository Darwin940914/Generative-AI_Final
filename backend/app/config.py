"""讀取環境變數設定。API Key 一律從環境變數（或 backend/.env）讀，不寫死在程式裡。"""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _split(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    # 模型混搭：拍照辨識 / 生成食譜用聰明的 Flash，邊煮邊問用又快又便宜的 Flash-Lite
    model_recognize: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL_RECOGNIZE", "gemini-3.8-flash").strip()
    )
    model_recipe: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL_RECIPE", "gemini-3.8-flash").strip()
    )
    model_chat: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL_CHAT", "gemini-3.5-flash-lite").strip()
    )
    # 主要模型太忙（503）時依序改用的備用模型，逗號分隔；留空就不換
    fallback_models: list[str] = field(
        default_factory=lambda: _split(os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.7-flash,gemini-3.5-flash"))
    )
    fallback_models_chat: list[str] = field(
        default_factory=lambda: _split(os.getenv("GEMINI_FALLBACK_MODELS_CHAT", "gemini-3.1-flash-lite"))
    )
    # 主要模型遇到暫時性錯誤時，總共嘗試幾次
    retry_attempts: int = field(default_factory=lambda: int(os.getenv("GEMINI_RETRY_ATTEMPTS", "3")))
    # 思考程度（Gemini 3 用 thinking_level 取代 thinking_budget）。
    # 留空 = 不傳，用模型預設（3.8 Flash 預設 medium、3.5 Flash-Lite 預設 minimal）。
    # 注意：3.8 Flash 只接受 low / medium / high，傳 minimal 會報錯。
    thinking_recognize: str = field(
        default_factory=lambda: os.getenv("GEMINI_THINKING_RECOGNIZE", "low").strip().lower()
    )
    thinking_recipe: str = field(
        default_factory=lambda: os.getenv("GEMINI_THINKING_RECIPE", "medium").strip().lower()
    )
    thinking_chat: str = field(
        default_factory=lambda: os.getenv("GEMINI_THINKING_CHAT", "").strip().lower()
    )
    db_path: Path = field(
        default_factory=lambda: (BACKEND_DIR / os.getenv("DB_PATH", "data/app.db")).resolve()
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _split(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )
    # ---- 部署到線上時的保護 ----
    # 有設定就要輸入密碼才能用；本機開發不設定就不用密碼
    app_password: str = field(default_factory=lambda: os.getenv("APP_PASSWORD", "").strip())
    # 呼叫 Gemini 的 API（辨識、食譜、問答）的次數上限
    rate_per_minute: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MINUTE", "10")))
    rate_per_day: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_DAY", "100")))
    # 全站每天的總上限，避免額度被用光
    global_per_day: int = field(default_factory=lambda: int(os.getenv("GLOBAL_LIMIT_PER_DAY", "500")))
    # 建置好的前端（frontend/dist），存在就由 FastAPI 直接提供網頁
    static_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("STATIC_DIR", str(BACKEND_DIR.parent / "frontend" / "dist"))
        ).resolve()
    )
    # 上傳圖片限制
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    image_max_side: int = 1536  # 縮圖後最長邊，省流量也省 token


settings = Settings()
