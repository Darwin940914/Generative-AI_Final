"""邊煮邊問。後端不存對話，前端每次把整段對話紀錄 + 食譜 + 庫存一起送來。"""
from fastapi import APIRouter, Depends, HTTPException
from google.genai import types

from ..config import settings
from ..security import rate_limit, require_password
from ..gemini_client import generate_text
from ..prompts import build_chat_system
from ..schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["邊煮邊問"], dependencies=[Depends(require_password), Depends(rate_limit)])


@router.post("/chat", response_model=ChatResponse)
async def cooking_chat(body: ChatRequest):
    if body.messages[-1].role != "user":
        raise HTTPException(status_code=422, detail="最後一則訊息必須是使用者的問題")

    contents = [
        types.Content(
            role="user" if m.role == "user" else "model",
            parts=[types.Part(text=m.content)],
        )
        for m in body.messages
    ]
    reply = await generate_text(
        contents=contents,
        model=settings.model_chat,
        thinking_level=settings.thinking_chat,
        system_instruction=build_chat_system(body.recipe, body.ingredients, body.seasonings),
    )
    return ChatResponse(reply=reply)
