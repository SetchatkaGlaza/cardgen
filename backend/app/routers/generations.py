from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..db import get_session
from ..models import Generation, User
from ..security import current_user
from ..services import excel, generation, seo
from ..services.ledger import InsufficientCredits

router = APIRouter(prefix="/api", tags=["генерации"])
STREAM_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


class GenIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    features: str = Field("", max_length=3000)
    keywords: list[str] = Field(default_factory=list, max_length=10)
    marketplace: str = Field("wb", pattern="^(wb|ozon|ym)$")
    tone: str = Field("selling", pattern="^(selling|neutral|premium|friendly)$")

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v):
        return [k.strip()[:80] for k in v if k and k.strip()]


def _no_credits(e: InsufficientCredits):
    raise HTTPException(402, {"message": "Закончились генерации. Выберите тариф, чтобы продолжить", "need": e.need,
                              "balance": e.have})


@router.post("/generate")
async def generate(body: GenIn, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    try:
        g, msgs = await generation.prepare(s, user.id, kind="generate", **body.model_dump())
    except InsufficientCredits as e:
        _no_credits(e)
    return StreamingResponse(generation.stream(user.id, g, msgs), media_type="text/event-stream", headers=STREAM_HEADERS)


async def _own(s: AsyncSession, user: User, gid: int) -> Generation:
    g = await s.get(Generation, gid)
    if not g or g.user_id != user.id:
        raise HTTPException(404, "Описание не найдено")
    return g


@router.post("/generations/{gid}/regenerate")
async def regenerate(gid: int, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    p = await _own(s, user, gid)
    try:
        g, msgs = await generation.prepare(s, user.id, kind="regenerate", title=p.title, features=p.features,
                                           keywords=p.keywords, marketplace=p.marketplace, tone=p.tone, parent=p)
    except InsufficientCredits as e:
        _no_credits(e)
    return StreamingResponse(generation.stream(user.id, g, msgs), media_type="text/event-stream", headers=STREAM_HEADERS)


@router.post("/generations/{gid}/shorten")
async def shorten(gid: int, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    p = await _own(s, user, gid)
    if p.status != "ok":
        raise HTTPException(400, "Нечего сокращать")
    try:
        g, msgs = await generation.prepare(s, user.id, kind="shorten", title=p.title, features=p.features,
                                           keywords=p.keywords, marketplace=p.marketplace, tone=p.tone, parent=p)
    except InsufficientCredits as e:
        _no_credits(e)
    return StreamingResponse(generation.stream(user.id, g, msgs), media_type="text/event-stream", headers=STREAM_HEADERS)


class SeoIn(BaseModel):
    text: str = Field(max_length=10000)
    keywords: list[str] = Field(default_factory=list, max_length=10)
    marketplace: str = Field("wb", pattern="^(wb|ozon|ym)$")


@router.post("/seo/check")
async def seo_check(body: SeoIn):
    """Проверка любого текста — без кредитов, работает и для своих описаний пользователя."""
    return seo.check(body.text, body.keywords, body.marketplace)


def _filter(stmt, user: User, q: str, marketplace: str, status: str):
    stmt = stmt.where(Generation.user_id == user.id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Generation.title.ilike(like), Generation.result.ilike(like)))
    if marketplace:
        stmt = stmt.where(Generation.marketplace == marketplace)
    if status:
        stmt = stmt.where(Generation.status == status)
    return stmt


@router.get("/generations")
async def history(q: str = "", marketplace: str = "", status: str = "", page: int = Query(1, ge=1),
                  per_page: int = Query(20, ge=1, le=100), user: User = Depends(current_user),
                  s: AsyncSession = Depends(get_session)):
    total = await s.scalar(_filter(select(func.count()).select_from(Generation), user, q, marketplace, status))
    rows = (await s.scalars(_filter(select(Generation), user, q, marketplace, status)
                            .order_by(Generation.id.desc()).offset((page - 1) * per_page).limit(per_page))).all()
    return {"items": [generation.gen_dict(g) for g in rows], "total": total, "page": page, "per_page": per_page}


@router.get("/generations/export")
async def export(q: str = "", marketplace: str = "", status: str = "", user: User = Depends(current_user),
                 s: AsyncSession = Depends(get_session)):
    rows = (await s.scalars(_filter(select(Generation), user, q, marketplace, status)
                            .order_by(Generation.id.desc()).limit(5000))).all()
    data = excel.history([generation.gen_dict(g) for g in rows], get_settings().tz)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="cardgen-history.xlsx"'})


@router.get("/generations/{gid}")
async def get_one(gid: int, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    return generation.gen_dict(await _own(s, user, gid))
