from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.entities import Claim, Farm, User
from app.schemas.fraud import FraudFeatureInput, FraudScoreResponse
from app.services.fraud_ml import get_fraud_engine

router = APIRouter(prefix="/fraud", tags=["AI Fraud Intelligence"])


@router.post("/score", response_model=FraudScoreResponse)
async def score_claim_fraud(payload: FraudFeatureInput):
    engine = get_fraud_engine()
    return engine.score(payload)


@router.get("/alerts")
async def list_fraud_alerts(
    min_score: float = Query(default=45.0, ge=0, le=100),
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Claim).where(Claim.fraud_score >= min_score).order_by(Claim.fraud_score.desc())
    if current_user.role != "PLATFORM_ADMIN":
        stmt = stmt.where(Claim.insurer_id == current_user.insurer_id)

    claims = (await db.execute(stmt)).scalars().all()
    if not claims:
        return []

    farmers_res = await db.execute(select(User).where(User.id.in_({c.farmer_id for c in claims})))
    farmer_map = {u.id: u for u in farmers_res.scalars().all()}
    farms_res = await db.execute(select(Farm).where(Farm.id.in_({c.farm_id for c in claims})))
    farm_map = {f.id: f for f in farms_res.scalars().all()}

    return [
        {
            "id": str(c.id),
            "claim_number": c.claim_number,
            "farmer_name": farmer_map[c.farmer_id].full_name if c.farmer_id in farmer_map else "Farmer",
            "village": farm_map[c.farm_id].village if c.farm_id in farm_map else "",
            "district": farm_map[c.farm_id].district if c.farm_id in farm_map else "",
            "crop_type": farm_map[c.farm_id].crop_type if c.farm_id in farm_map else "",
            "damage_cause": c.damage_cause,
            "claimed_amount": float(c.claimed_amount),
            "fraud_score": float(c.fraud_score),
            "fraud_risk_level": c.fraud_risk_level,
            "fraud_reasons": c.fraud_reasons,
            "status": c.status,
            "created_at": c.created_at.isoformat(),
        }
        for c in claims
    ]
