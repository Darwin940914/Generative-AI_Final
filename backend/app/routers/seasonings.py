"""常備調味料 CRUD（存在 SQLite）。"""
from fastapi import APIRouter, HTTPException, Response

from .. import database as db
from ..schemas import Seasoning, SeasoningCreate, SeasoningUpdate

router = APIRouter(prefix="/seasonings", tags=["調味料"])


@router.get("", response_model=list[Seasoning])
def list_seasonings():
    return db.list_seasonings()


@router.post("", response_model=Seasoning, status_code=201)
def create_seasoning(body: SeasoningCreate):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="調味料名稱不能空白")
    try:
        return db.add_seasoning(name, body.checked)
    except db.DuplicateNameError:
        raise HTTPException(status_code=409, detail=f"「{name}」已經在清單裡了")


@router.patch("/{seasoning_id}", response_model=Seasoning)
def update_seasoning(seasoning_id: int, body: SeasoningUpdate):
    name = body.name.strip() if body.name is not None else None
    try:
        return db.update_seasoning(seasoning_id, name=name, checked=body.checked)
    except db.NotFoundError:
        raise HTTPException(status_code=404, detail="找不到這個調味料")
    except db.DuplicateNameError:
        raise HTTPException(status_code=409, detail=f"「{name}」已經在清單裡了")


@router.delete("/{seasoning_id}", status_code=204)
def delete_seasoning(seasoning_id: int):
    try:
        db.delete_seasoning(seasoning_id)
    except db.NotFoundError:
        raise HTTPException(status_code=404, detail="找不到這個調味料")
    return Response(status_code=204)
