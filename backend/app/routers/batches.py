import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Batch, User
from ..security import current_user
from ..services import batch as batch_svc
from ..services import excel
from ..services.ledger import InsufficientCredits, balance

router = APIRouter(prefix="/api/batches", tags=["пакетная обработка"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_FILE = 5 * 1024 * 1024


def batch_dict(b: Batch) -> dict:
    return {"id": b.id, "filename": b.filename, "status": b.status, "total": b.total, "done": b.done, "failed": b.failed,
            "marketplace": b.marketplace, "tone": b.tone, "error": b.error, "has_result": bool(b.result_file),
            "created_at": b.created_at.isoformat() if b.created_at else None,
            "started_at": b.started_at.isoformat() if b.started_at else None,
            "finished_at": b.finished_at.isoformat() if b.finished_at else None,
            "preview": [r["title"] for r in (b.rows or [])[:5]]}


@router.get("/template")
async def template():
    return Response(excel.template(), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="cardgen-template.xlsx"'})


@router.post("/preview")
async def preview(file: UploadFile = File(...), user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    """Разобрать файл и показать, сколько товаров найдено и хватит ли кредитов, — до запуска."""
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Файл больше 5 МБ")
    try:
        rows = excel.parse(data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"count": len(rows), "rows": rows[:5], "balance": await balance(s, user.id)}


@router.post("")
async def create(file: UploadFile = File(...), marketplace: str = Form("wb"), tone: str = Form("selling"),
                 user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    if marketplace not in ("wb", "ozon", "ym") or tone not in ("selling", "neutral", "premium", "friendly"):
        raise HTTPException(400, "Неверные параметры")
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Файл больше 5 МБ")
    try:
        rows = excel.parse(data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        b = await batch_svc.create(s, user.id, file.filename or "товары.xlsx", rows, marketplace, tone)
    except InsufficientCredits as e:
        raise HTTPException(402, {"message": f"В файле {e.need} товаров, а на балансе {e.have} генераций", "need": e.need,
                                  "balance": e.have})
    await batch_svc.enqueue(b.id)
    return batch_dict(b)


@router.get("")
async def list_batches(user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    rows = (await s.scalars(select(Batch).where(Batch.user_id == user.id).order_by(Batch.id.desc()).limit(50))).all()
    return [batch_dict(b) for b in rows]


async def _own(s, user, bid) -> Batch:
    b = await s.get(Batch, bid)
    if not b or b.user_id != user.id:
        raise HTTPException(404, "Пакет не найден")
    return b


@router.get("/{bid}")
async def get_batch(bid: int, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    return batch_dict(await _own(s, user, bid))


@router.get("/{bid}/result")
async def result(bid: int, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    b = await _own(s, user, bid)
    if not b.result_file or not os.path.exists(b.result_file):
        raise HTTPException(404, "Результат ещё не готов")
    return FileResponse(b.result_file, media_type=XLSX, filename=f"cardgen-batch-{b.id}.xlsx")
