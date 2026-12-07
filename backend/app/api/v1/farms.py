import re
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import Farm, User
from app.schemas.farmer import FarmCreate, FarmOut
from app.services.audit import write_audit_log
from app.services.storage import upload_file_to_storage

router = APIRouter(prefix="/farms", tags=["Farms"])


@router.get("", response_model=List[FarmOut])
async def list_farms(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Farm).order_by(Farm.created_at.desc())
    if current_user.role == "FARMER":
        stmt = stmt.where(Farm.farmer_id == current_user.id)
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=FarmOut, status_code=status.HTTP_201_CREATED)
async def create_farm(
    payload: FarmCreate,
    current_user: User = Depends(require_roles("FARMER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    farm = Farm(
        farmer_id=current_user.id,
        farm_name=payload.farm_name.strip(),
        land_area_acres=payload.land_area_acres,
        survey_khasra_no=payload.survey_khasra_no.strip(),
        survey_number=re.sub(r"\s+", "", payload.survey_khasra_no.strip()).upper(),
        landowner_ref=payload.landowner_ref.strip() if payload.landowner_ref else None,
        crop_type=payload.crop_type.strip(),
        season=payload.season,
        village=payload.village.strip(),
        district=payload.district.strip(),
        state=payload.state.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        irrigation_type=payload.irrigation_type,
        soil_type=payload.soil_type,
        is_verified=True,
    )
    db.add(farm)
    await db.flush()
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=None,
        action="FARM_REGISTERED",
        entity_type="farm",
        entity_id=str(farm.id),
        details={"khasra": farm.survey_khasra_no, "crop": farm.crop_type, "acres": float(farm.land_area_acres)},
    )
    return farm


@router.post("/{farm_id}/document", response_model=FarmOut)
async def upload_farm_document(
    farm_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("FARMER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Farm).where(Farm.id == farm_id))
    farm = res.scalar_one_or_none()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")
    if current_user.role == "FARMER" and farm.farmer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    url, path = await upload_file_to_storage(
        bucket="farm-documents",
        file_bytes=content,
        original_filename=file.filename or "land-record.pdf",
        content_type=file.content_type or "application/pdf",
    )
    farm.land_document_url = url
    farm.land_document_path = path
    await db.flush()
    return farm


@router.get("/{farm_id}", response_model=FarmOut)
async def get_farm(
    farm_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Farm).where(Farm.id == farm_id))
    farm = res.scalar_one_or_none()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")
    if current_user.role == "FARMER" and farm.farmer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    return farm
