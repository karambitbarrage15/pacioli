import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.recon import AuditEvent


def log_audit_event(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str | int,
    summary: str,
    actor=None,
    payload: dict[str, Any] | None = None,
) -> AuditEvent:
    """Append an immutable audit trail event inside the caller's DB transaction."""
    event = AuditEvent(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        actor_id=getattr(actor, "id", None) if actor is not None else None,
        actor_email=getattr(actor, "email", None) if actor is not None else "system@clearline.local",
        actor_role=getattr(actor, "role", None) if actor is not None else "SYSTEM",
        summary=summary[:255],
        payload_json=json.dumps(payload, default=str) if payload is not None else None,
    )
    db.add(event)
    return event
