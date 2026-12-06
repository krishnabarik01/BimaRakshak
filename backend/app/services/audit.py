from typing import Any, Dict, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditLog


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
) -> None:
    log = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        insurer_id=insurer_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(log)
    await db.flush()
