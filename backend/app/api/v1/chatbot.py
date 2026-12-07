from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.entities import Claim, FarmerPolicy, User
from app.services.chatbot import analyze_scam_message, generate_assistant_reply

router = APIRouter(prefix="/chatbot", tags=["ClaimSaathi AI Assistant"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    language: str = Field(default="en", pattern="^(en|hi|or)$")


class ScamCheckRequest(BaseModel):
    message: str = Field(..., min_length=3, max_length=2000)
    language: str = Field(default="en", pattern="^(en|hi|or)$")


@router.post("/ask")
async def ask_chatbot(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    context_note = ""
    if current_user.role == "FARMER":
        policies = (
            await db.execute(select(FarmerPolicy).where(FarmerPolicy.farmer_id == current_user.id))
        ).scalars().all()
        claims = (
            await db.execute(
                select(Claim).where(Claim.farmer_id == current_user.id).order_by(Claim.created_at.desc()).limit(5)
            )
        ).scalars().all()
        active_cnt = sum(1 for p in policies if p.status == "ACTIVE")
        rem_total = sum(max(0.0, float(p.sum_insured) - float(p.total_approved or 0)) for p in policies if p.status == "ACTIVE")
        claims_desc = "; ".join(
            f"{c.claim_number}: {c.status} ({c.damage_cause}, {c.incident_date})"
            for c in claims[:3]
        )
        context_note = (
            f"Account summary: {active_cnt} active policies (INR {rem_total:,.0f} remaining cover), "
            f"{len(claims)} recent claim(s)"
            + (f" [{claims_desc}]." if claims_desc else ".")
        )

    return await generate_assistant_reply(
        message=payload.message,
        language=payload.language,
        context_summary=context_note,
    )


@router.post("/scam-check")
async def scam_check(
    payload: ScamCheckRequest,
    current_user: User = Depends(get_current_user),
):
    return await analyze_scam_message(message=payload.message, language=payload.language)
