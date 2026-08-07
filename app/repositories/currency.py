from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Currency


class CurrencyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self, code: str) -> bool:
        return await self._session.get(Currency, code) is not None
