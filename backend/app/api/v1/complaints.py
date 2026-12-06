from typing import List
from uuid import UUID
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import Complaint, User
from app.schemas.farmer import ComplaintCreate, ComplaintOut, ComplaintUpdate
from app.services.audit import write_audit_log

router = APIRouter(prefix="/complaints", tags=["Grievances & Complaints"])


@router.get("", response_model=List[ComplaintOut])
async def list_complaints(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Complaint).order_by(Complaint.created_at.desc())
    if current_user.role == "FARMER":
        stmt = stmt.where(Complaint.farmer_id == current_user.id)
    elif current_user.role in ("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR"):
        stmt = stmt.where(Complaint.insurer_id == current_user.insurer_id)
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def create_complaint(
    payload: ComplaintCreate,
    current_user: User = Depends(require_roles("FARMER")),
    db: AsyncSession = Depends(get_db),
):
    ticket = f"GRV-{uuid.uuid4().hex[:7].upper()}"
    complaint = Complaint(
        ticket_number=ticket,
        farmer_id=current_user.id,
        insurer_id=payload.insurer_id,
        claim_id=payload.claim_id,
        category=payload.category,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        status="OPEN",
    )
    db.add(complaint)
    await db.flush()
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=payload.insurer_id,
        action="COMPLAINT_CREATED",
        entity_type="complaint",
        entity_id=str(complaint.id),
        details={"ticket": ticket, "category": payload.category},
    )
    return complaint


@router.patch("/{complaint_id}", response_model=ComplaintOut)
async def update_complaint(
    complaint_id: UUID,
    payload: ComplaintUpdate,
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = res.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if current_user.role != "PLATFORM_ADMIN" and complaint.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Access denied")

    complaint.status = payload.status
    if payload.resolution_note is not None:
        complaint.resolution_note = payload.resolution_note
    if payload.status in ("RESOLVED", "CLOSED"):
        complaint.resolved_by = current_user.id
    await db.flush()
    await db.refresh(complaint)
    return complaint
