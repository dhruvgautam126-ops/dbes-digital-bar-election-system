"""Append-only SHA-256 hash-chained audit logging and security event telemetry."""

from datetime import datetime, timezone
import json
from typing import Any
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.audit.models import AuditEvent, SecurityEvent
from app.core.security import sha256_hex

GENESIS_HASH = "0" * 64
AUDIT_ADVISORY_LOCK_ID = 72839104


def compute_audit_event_hash(
    *,
    prev_hash: str,
    created_at: datetime,
    actor_user_id: uuid.UUID | None,
    jurisdiction_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str | None,
    payload: dict[str, Any],
) -> str:
    canonical_payload = json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)
    ts_utc = created_at.astimezone(timezone.utc).isoformat()
    material = "|".join(
        [
            prev_hash,
            ts_utc,
            str(actor_user_id) if actor_user_id else "system",
            str(jurisdiction_id) if jurisdiction_id else "global",
            action,
            target_type,
            target_id or "",
            canonical_payload,
        ]
    )
    return sha256_hex(material)


def record_audit_event(
    db: Session,
    *,
    actor_user_id: uuid.UUID | None,
    actor_role_snapshot: str,
    jurisdiction_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str | uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
    ip_address: str | None = None,
    request_id: str | None = None,
) -> AuditEvent:
    """Append a tamper-evident hash-chained audit record inside the current DB transaction."""
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": AUDIT_ADVISORY_LOCK_ID})

    latest = db.execute(
        select(AuditEvent).order_by(AuditEvent.sequence_no.desc()).limit(1)
    ).scalar_one_or_none()
    prev_hash = latest.event_hash if latest else GENESIS_HASH
    created_at = datetime.now(timezone.utc)
    target_id_str = str(target_id) if target_id is not None else None
    clean_payload = payload or {}

    event_hash = compute_audit_event_hash(
        prev_hash=prev_hash,
        created_at=created_at,
        actor_user_id=actor_user_id,
        jurisdiction_id=jurisdiction_id,
        action=action,
        target_type=target_type,
        target_id=target_id_str,
        payload=clean_payload,
    )

    event = AuditEvent(
        actor_user_id=actor_user_id,
        actor_role_snapshot=actor_role_snapshot,
        jurisdiction_id=jurisdiction_id,
        action=action,
        target_type=target_type,
        target_id=target_id_str,
        ip_address=ip_address,
        request_id=request_id,
        payload_json=clean_payload,
        prev_hash=prev_hash,
        event_hash=event_hash,
        created_at=created_at,
    )
    db.add(event)
    db.flush()
    return event


def verify_audit_chain(db: Session) -> dict[str, Any]:
    """Walk all audit events in sequence order and verify unbroken SHA-256 hash chaining."""
    events = db.execute(select(AuditEvent).order_by(AuditEvent.sequence_no.asc())).scalars().all()
    expected_prev = GENESIS_HASH
    for idx, ev in enumerate(events):
        if ev.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_events": len(events),
                "verified_events": idx,
                "broken_at_sequence": ev.sequence_no,
                "reason": "prev_hash_mismatch",
                "latest_hash": expected_prev,
            }
        recomputed = compute_audit_event_hash(
            prev_hash=ev.prev_hash,
            created_at=ev.created_at,
            actor_user_id=ev.actor_user_id,
            jurisdiction_id=ev.jurisdiction_id,
            action=ev.action,
            target_type=ev.target_type,
            target_id=ev.target_id,
            payload=ev.payload_json or {},
        )
        if recomputed != ev.event_hash:
            return {
                "valid": False,
                "total_events": len(events),
                "verified_events": idx,
                "broken_at_sequence": ev.sequence_no,
                "reason": "event_hash_mismatch",
                "latest_hash": expected_prev,
            }
        expected_prev = ev.event_hash

    return {
        "valid": True,
        "total_events": len(events),
        "verified_events": len(events),
        "broken_at_sequence": None,
        "reason": "chain_intact",
        "latest_hash": expected_prev,
    }


def record_security_event(
    db: Session,
    *,
    event_type: str,
    severity: str,
    user_id: uuid.UUID | None = None,
    jurisdiction_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    details: dict[str, Any] | None = None,
) -> SecurityEvent:
    """Persist a security monitoring telemetry event."""
    sec_event = SecurityEvent(
        event_type=event_type,
        severity=severity,
        user_id=user_id,
        jurisdiction_id=jurisdiction_id,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255] if user_agent else None,
        details=details or {},
    )
    db.add(sec_event)
    db.flush()
    return sec_event
