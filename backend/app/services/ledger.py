"""Кредиты: блокировка перед генерацией, списание после успеха, возврат при ошибке.

Все операции — новые строки в credit_ledger, баланс считается суммой. Перед блокировкой строка
пользователя берётся FOR UPDATE, поэтому две одновременные генерации не уведут баланс в минус.
"""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CreditEntry, User


class InsufficientCredits(Exception):
    def __init__(self, need: int, have: int):
        super().__init__(f"Нужно кредитов: {need}, на балансе: {have}")
        self.need, self.have = need, have


async def balance(s: AsyncSession, user_id: int) -> int:
    v = await s.scalar(select(func.coalesce(func.sum(CreditEntry.amount), 0)).where(CreditEntry.user_id == user_id))
    return int(v or 0)


async def hold(s: AsyncSession, user_id: int, n: int, ref: str, note: str = "") -> None:
    """Заблокировать n кредитов. Коммит — на вызывающей стороне (сразу после, до вызова нейросети)."""
    # FOR NO KEY UPDATE: параллельные блокировки одного пользователя идут строго по очереди, но не конфликтуют
    # с FOR KEY SHARE, который PostgreSQL берёт на users при вставке строк с внешним ключом (generations,
    # batches). Обычный FOR UPDATE здесь давал deadlock при одновременных запросах.
    await s.scalar(select(User.id).where(User.id == user_id).with_for_update(key_share=True))
    have = await balance(s, user_id)
    if have < n:
        raise InsufficientCredits(n, have)
    s.add(CreditEntry(user_id=user_id, amount=-n, kind="hold", ref=ref, note=note))


def settle(s: AsyncSession, user_id: int, n: int, ref: str, success: bool, note: str = "") -> None:
    """Закрыть блокировку: вернуть её и, если генерация удалась, списать."""
    s.add(CreditEntry(user_id=user_id, amount=n, kind="release", ref=ref, note=note))
    if success:
        s.add(CreditEntry(user_id=user_id, amount=-n, kind="charge", ref=ref, note=note))


async def grant(s: AsyncSession, user_id: int, n: int, kind: str, ref: str, idem_key: str | None, note: str = "") -> bool:
    """Начислить кредиты. С idem_key повторный вызов ничего не делает и возвращает False."""
    if idem_key and await s.scalar(select(CreditEntry.id).where(CreditEntry.idem_key == idem_key)):
        return False
    s.add(CreditEntry(user_id=user_id, amount=n, kind=kind, ref=ref, idem_key=idem_key, note=note))
    try:
        await s.flush()
    except IntegrityError:  # параллельный вебхук успел раньше
        await s.rollback()
        return False
    return True
