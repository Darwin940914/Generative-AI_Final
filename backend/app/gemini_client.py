"""
包一層 google-genai SDK，所有呼叫 Gemini 的地方都經過這裡。
- generate_json：用 response_schema 強制回傳固定格式 JSON，直接拿到 Pydantic 物件
- generate_text：一般文字回答（邊煮邊問用）

Gemini 3 系列注意事項：
- 不要再傳 temperature / top_p / top_k（已棄用，之後的模型會直接回 400）
- 用 thinking_level 控制思考程度，不再用 thinking_budget
- 對話的最後一個回合必須是 user，不能預先塞 model 回合
"""
from typing import TypeVar

from fastapi import HTTPException
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from .config import settings

T = TypeVar("T", bound=BaseModel)

_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=500,
            detail="後端沒有設定 GEMINI_API_KEY，請在 backend/.env 填入後重新啟動。",
        )
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def _thinking(level: str) -> types.ThinkingConfig | None:
    """level 留空就不傳，讓模型用預設值。"""
    return types.ThinkingConfig(thinking_level=level) if level else None


def _api_error(e: errors.APIError, model: str) -> HTTPException:
    code = getattr(e, "code", None)
    if code == 429:
        return HTTPException(status_code=429, detail="Gemini 免費額度用完或太頻繁，請等一下再試。")
    if code in (401, 403):
        return HTTPException(status_code=502, detail="Gemini API Key 無效或沒有權限，請檢查 .env。")
    if code == 404:
        return HTTPException(status_code=502, detail=f"找不到模型「{model}」，請檢查 .env 的模型名稱。")
    if code == 400:
        return HTTPException(
            status_code=502,
            detail=f"模型「{model}」不接受這個請求（常見原因：thinking_level 設定不支援），錯誤：{e}",
        )
    return HTTPException(status_code=502, detail=f"Gemini API 呼叫失敗：{e}")


async def generate_json(
    contents: list | str,
    schema: type[T],
    *,
    model: str,
    thinking_level: str = "",
    system_instruction: str | None = None,
) -> T:
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=schema,
        thinking_config=_thinking(thinking_level),
    )
    try:
        resp = await get_client().aio.models.generate_content(
            model=model, contents=contents, config=config
        )
    except errors.APIError as e:
        raise _api_error(e, model) from e

    parsed = resp.parsed
    if isinstance(parsed, schema):
        return parsed
    # 保險：SDK 沒幫忙解析時自己解析一次
    try:
        return schema.model_validate_json(resp.text or "")
    except ValidationError as e:
        raise HTTPException(status_code=502, detail="AI 回傳的格式不正確，請再試一次。") from e


async def generate_text(
    contents: list,
    *,
    model: str,
    thinking_level: str = "",
    system_instruction: str | None = None,
) -> str:
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        thinking_config=_thinking(thinking_level),
    )
    try:
        resp = await get_client().aio.models.generate_content(
            model=model, contents=contents, config=config
        )
    except errors.APIError as e:
        raise _api_error(e, model) from e
    text = (resp.text or "").strip()
    if not text:
        raise HTTPException(status_code=502, detail="AI 沒有回覆內容，請換個問法再試一次。")
    return text
