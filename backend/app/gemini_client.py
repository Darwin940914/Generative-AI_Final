"""
包一層 google-genai SDK，所有呼叫 Gemini 的地方都經過這裡。
- generate_json：用 response_schema 強制回傳固定格式 JSON，直接拿到 Pydantic 物件
- generate_text：一般文字回答（邊煮邊問用）

Gemini 3 系列注意事項：
- 不要再傳 temperature / top_p / top_k（已棄用，之後的模型會直接回 400）
- 用 thinking_level 控制思考程度，不再用 thinking_budget
- 對話的最後一個回合必須是 user，不能預先塞 model 回合

模型太忙（503）時：先等一下重試，還是不行就依序換成備用模型。
"""
import asyncio
import logging
from collections.abc import Callable
from typing import TypeVar

from fastapi import HTTPException
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from .config import settings

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("gemini")

RETRY_CODES = {500, 502, 503, 504}        # 暫時性錯誤：重試
FALLBACK_CODES = RETRY_CODES | {429}      # 這些錯誤可以換備用模型試試
RETRY_DELAYS = [1.0, 2.0, 4.0]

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
    if code in RETRY_CODES:
        return HTTPException(
            status_code=503,
            detail="Gemini 現在使用的人太多，已經自動重試並換用備用模型，還是沒有成功。請過一分鐘再試一次。",
        )
    if code == 400:
        return HTTPException(
            status_code=502,
            detail=f"模型「{model}」不接受這個請求（常見原因：thinking_level 設定不支援），錯誤：{e}",
        )
    return HTTPException(status_code=502, detail=f"Gemini API 呼叫失敗：{e}")


def _candidates(model: str, thinking_level: str) -> list[tuple[str, str]]:
    fallbacks = settings.fallback_models_chat if model == settings.model_chat else settings.fallback_models
    # 備用模型不傳 thinking_level，用各自的預設值，避免不支援的設定造成 400
    return [(model, thinking_level)] + [(m, "") for m in fallbacks if m and m != model]


async def _generate(contents, model: str, thinking_level: str, make_config: Callable[[str], types.GenerateContentConfig]):
    first_error: tuple[errors.APIError, str] | None = None
    for i, (m, level) in enumerate(_candidates(model, thinking_level)):
        attempts = max(1, settings.retry_attempts) if i == 0 else 1
        for a in range(attempts):
            try:
                resp = await get_client().aio.models.generate_content(
                    model=m, contents=contents, config=make_config(level)
                )
                if i > 0:
                    log.warning("主要模型 %s 失敗，改用備用模型 %s 成功", model, m)
                return resp
            except errors.APIError as e:
                code = getattr(e, "code", None)
                if first_error is None:
                    first_error = (e, m)
                if i == 0 and code not in FALLBACK_CODES:
                    raise _api_error(e, m) from e  # 例如 Key 錯誤、參數錯誤：換模型也沒用
                if code in RETRY_CODES and a < attempts - 1:
                    log.warning("%s 回傳 %s，%.0f 秒後重試", m, code, RETRY_DELAYS[a])
                    await asyncio.sleep(RETRY_DELAYS[min(a, len(RETRY_DELAYS) - 1)])
                    continue
                log.warning("%s 回傳 %s，換下一個模型", m, code)
                break
    e, m = first_error
    raise _api_error(e, m) from e


async def generate_json(
    contents: list | str,
    schema: type[T],
    *,
    model: str,
    thinking_level: str = "",
    system_instruction: str | None = None,
) -> T:
    def make_config(level: str) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=schema,
            thinking_config=_thinking(level),
        )

    resp = await _generate(contents, model, thinking_level, make_config)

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
    def make_config(level: str) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            thinking_config=_thinking(level),
        )

    resp = await _generate(contents, model, thinking_level, make_config)
    text = (resp.text or "").strip()
    if not text:
        raise HTTPException(status_code=502, detail="AI 沒有回覆內容，請換個問法再試一次。")
    return text
