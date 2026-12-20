"""第二階段：上傳冰箱照片 → Gemini 看圖辨識食材。
後端先用 Pillow 轉正、轉成 JPEG、縮圖，再送給模型。"""
import io

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from google.genai import types
from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import settings
from ..security import rate_limit, require_password
from ..gemini_client import generate_json
from ..prompts import RECOGNIZE_PROMPT
from ..schemas import RecognitionResponse, RecognitionResult

router = APIRouter(tags=["圖片辨識"], dependencies=[Depends(require_password), Depends(rate_limit)])


def preprocess_image(raw: bytes) -> bytes:
    """轉正（手機照片的 EXIF 方向）、轉 RGB、縮到最長邊 image_max_side、輸出 JPEG。"""
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=400,
            detail="看不懂這個圖片格式，請改用 JPG 或 PNG（iPhone 的 HEIC 可以先在相簿轉成 JPG）。",
        )
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.thumbnail((settings.image_max_side, settings.image_max_side))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()


@router.post("/recognize", response_model=RecognitionResponse)
async def recognize_ingredients(file: UploadFile = File(...)):
    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="請上傳圖片檔")
    raw = await file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="圖片太大了，請小於 10 MB")
    if not raw:
        raise HTTPException(status_code=400, detail="檔案是空的")

    jpeg = preprocess_image(raw)
    result = await generate_json(
        contents=[types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"), RECOGNIZE_PROMPT],
        schema=RecognitionResult,
        model=settings.model_recognize,
        thinking_level=settings.thinking_recognize,
    )
    items = [it for it in result.items if it.name.strip()]
    return RecognitionResponse(items=items)
