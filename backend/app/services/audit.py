from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Dict, Optional
from uuid import UUID
import uuid

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditLog


def compute_audit_hash(
    *,
    prev_hash: str,
    log_id: Any,
    actor_id: Optional[Any],
    actor_role: Optional[str],
    insurer_id: Optional[Any],
    action: str,
    entity_type: str,
    entity_id: str,
    details: Optional[Dict[str, Any]],
) -> str:
    canonical = json.dumps(
        {
            "prev_hash": prev_hash,
            "id": str(log_id),
            "actor_id": str(actor_id) if actor_id else None,
            "actor_role": actor_role,
            "insurer_id": str(insurer_id) if insurer_id else None,
            "action": action,
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "details": details or {},
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def _get_prev_hash(db: AsyncSession) -> str:
    try:
        res = (await db.execute(text("SELECT public.get_latest_audit_hash()"))).scalar_one_or_none()
        if res:
            return str(res)
    except Exception:
        try:
            row = (
                await db.execute(
                    select(AuditLog.hash)
                    .where(AuditLog.hash.is_not(None))
                    .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if row:
                return str(row)
        except Exception:
            pass
    return "GENESIS"


async def write_audit_log(
    db: AsyncSession,
    actor_id: Optional[UUID],
    actor_role: Optional[str],
    insurer_id: Optional[UUID],
    action: str,
    entity_type: str,
    entity_id: str,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    prev_hash = await _get_prev_hash(db)
    log_id = uuid.uuid4()
    clean_details = json.loads(json.dumps(details or {}, default=str))
    record_hash = compute_audit_hash(
        prev_hash=prev_hash,
        log_id=log_id,
        actor_id=actor_id,
        actor_role=actor_role,
        insurer_id=insurer_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=clean_details,
    )
    log = AuditLog(
        id=log_id,
        actor_id=actor_id,
        actor_role=actor_role,
        insurer_id=insurer_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=clean_details,
        ip_address=ip_address,
        prev_hash=prev_hash,
        hash=record_hash,
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
    await db.flush()
    return log


async def verify_audit_chain(db: AsyncSession) -> Dict[str, Any]:
    legacy_unhashed = int(
        (await db.execute(select(func.count(AuditLog.id)).where(AuditLog.hash.is_(None)))).scalar_one()
    )
    rows = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.hash.is_not(None))
            .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
        )
    ).scalars().all()

    expected_prev = "GENESIS"
    for idx, row in enumerate(rows):
        if row.prev_hash != expected_prev:
            return {
                "intact": False,
                "status": "Chain broken",
                "total_checked": idx + 1,
                "legacy_unhashed": legacy_unhashed,
                "first_broken_id": str(row.id),
                "first_broken_reason": f"prev_hash mismatch (expected {expected_prev[:12]}..., got {str(row.prev_hash)[:12]}...)",
            }
        recomputed = compute_audit_hash(
            prev_hash=row.prev_hash,
            log_id=row.id,
            actor_id=row.actor_id,
            actor_role=row.actor_role,
            insurer_id=row.insurer_id,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            details=row.details or {},
        )
        if row.hash != recomputed:
            return {
                "intact": False,
                "status": "Chain broken",
                "total_checked": idx + 1,
                "legacy_unhashed": legacy_unhashed,
                "first_broken_id": str(row.id),
                "first_broken_reason": "Record payload hash mismatch (record appears tampered after write).",
            }
        expected_prev = row.hash

    return {
        "intact": True,
        "status": "Chain intact",
        "total_checked": len(rows),
        "legacy_unhashed": legacy_unhashed,
        "first_broken_id": None,
        "first_broken_reason": None,
    }
