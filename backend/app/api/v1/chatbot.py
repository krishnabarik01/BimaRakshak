from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.entities import Claim, FarmerPolicy, User
from app.services.chatbot import generate_assistant_reply

router = APIRouter(prefix="/chatbot", tags=["AI Assistant"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    language: str = Field(default="en", pattern="^(en|hi|or)$")


@router.post("/ask")
async def ask_chatbot(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    context_note = ""
    if current_user.role == "FARMER":
        pol_count_res = await db.execute(
            select(FarmerPolicy).where(FarmerPolicy.farmer_id == current_user.id)
        )
        policies = pol_count_res.scalars().all()
        claim_res = await db.execute(
            select(Claim).where(Claim.farmer_id == current_user.id)
        )
        claims = claim_res.scalars().all()
        context_note = f"Your account: {len(policies)} enrolled policies, {len(claims)} claims."

    return generate_assistant_reply(
        message=payload.message,
        language=payload.language,
        context_summary=context_note,
    )
