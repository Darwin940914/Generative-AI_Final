"""常備調味料 CRUD（存在 SQLite，每個使用者各自一份）。"""
from fastapi import APIRouter, Depends, HTTPException, Response

from .. import database as db
from ..schemas import Seasoning, SeasoningCreate, SeasoningUpdate
from ..security import client_id, require_password

router = APIRouter(prefix="/seasonings", tags=["調味料"], dependencies=[Depends(require_password)])


@router.get("", response_model=list[Seasoning])
def list_seasonings(owner: str = Depends(client_id)):
    return db.list_seasonings(owner)


@router.post("", response_model=Seasoning, status_code=201)
def create_seasoning(body: SeasoningCreate, owner: str = Depends(client_id)):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="調味料名稱不能空白")
    try:
        return db.add_seasoning(owner, name, body.checked)
    except db.DuplicateNameError:
        raise HTTPException(status_code=409, detail=f"「{name}」已經在清單裡了")


@router.patch("/{seasoning_id}", response_model=Seasoning)
def update_seasoning(seasoning_id: int, body: SeasoningUpdate, owner: str = Depends(client_id)):
    name = body.name.strip() if body.name is not None else None
    try:
        return db.update_seasoning(owner, seasoning_id, name=name, checked=body.checked)
    except db.NotFoundError:
        raise HTTPException(status_code=404, detail="找不到這個調味料")
    except db.DuplicateNameError:
        raise HTTPException(status_code=409, detail=f"「{name}」已經在清單裡了")


@router.delete("/{seasoning_id}", status_code=204)
def delete_seasoning(seasoning_id: int, owner: str = Depends(client_id)):
    try:
        db.delete_seasoning(owner, seasoning_id)
    except db.NotFoundError:
        raise HTTPException(status_code=404, detail="找不到這個調味料")
    return Response(status_code=204)
