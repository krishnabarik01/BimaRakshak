from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Insurer
from app.schemas.policy import InsurerSummary

router = APIRouter(prefix="/insurers", tags=["Insurers"])


@router.get("", response_model=List[InsurerSummary])
async def list_active_insurers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Insurer).where(Insurer.status == "ACTIVE").order_by(Insurer.rating.desc())
    )
    return result.scalars().all()
