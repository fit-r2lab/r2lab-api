"""
Availability of the nodes of the testbed, by slot number.

A node with no row is available; a change is recorded in an event log
that can be read back as the history of the node.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlmodel import Session, select

from ..config import settings
from ..database import get_db
from ..dependencies import require_admin
from ..models.node_availability import NodeAvailability, NodeAvailabilityEvent
from ..models.user import User
from ..schemas import (NodeAvailabilityEventRead, NodeAvailabilityRead,
                       NodeAvailabilitySet)

router = APIRouter(prefix="/nodes", tags=["nodes"])


def _check_node(node_id: int):
    if not 1 <= node_id <= settings.node_max:
        raise HTTPException(
            status_code=404,
            detail=f"No such node {node_id} - expecting 1..{settings.node_max}")


def _read(node_id: int, row: NodeAvailability | None) -> NodeAvailabilityRead:
    if row is None:
        return NodeAvailabilityRead(node_id=node_id, status="ok")
    return NodeAvailabilityRead(
        node_id=node_id, status=row.status, reason=row.reason,
        since=row.since, set_by=row.set_by)


@router.get("/availability", response_model=list[NodeAvailabilityRead])
def list_availability(db: Session = Depends(get_db)):
    """The nodes that have a row; any other node is available."""
    rows = db.exec(
        select(NodeAvailability).order_by(NodeAvailability.node_id)).all()
    return [_read(row.node_id, row) for row in rows]


@router.get("/{node_id}/availability", response_model=NodeAvailabilityRead)
def get_availability(node_id: int, db: Session = Depends(get_db)):
    _check_node(node_id)
    return _read(node_id, db.get(NodeAvailability, node_id))


@router.put("/{node_id}/availability", response_model=NodeAvailabilityRead)
def set_availability(
    node_id: int,
    body: NodeAvailabilitySet,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """
    Idempotent: nothing changes, and nothing is logged, if the status
    and the reason are already as requested; `since` only moves when the
    status changes. An available node has no reason.
    """
    _check_node(node_id)
    reason = body.reason if body.status == "ko" else None
    now = datetime.now(timezone.utc)
    row = db.get(NodeAvailability, node_id)
    previous_status = row.status if row else "ok"
    previous_reason = row.reason if row else None
    if previous_status == body.status and previous_reason == reason:
        return _read(node_id, row)
    if row is None:
        row = NodeAvailability(node_id=node_id, status=body.status, since=now)
    elif previous_status != body.status:
        row.since = now
    row.status = body.status
    row.reason = reason
    row.set_by = admin.email
    db.add(row)
    db.add(NodeAvailabilityEvent(
        node_id=node_id, status=body.status, reason=reason,
        at=now, set_by=admin.email))
    db.commit()
    db.refresh(row)
    return _read(node_id, row)


@router.delete("/{node_id}/availability", status_code=status.HTTP_204_NO_CONTENT)
def forget_availability(
    node_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Back to the default, available; logged if the node was not ok."""
    _check_node(node_id)
    row = db.get(NodeAvailability, node_id)
    if row is not None:
        if row.status != "ok":
            db.add(NodeAvailabilityEvent(
                node_id=node_id, status="ok", reason=None,
                at=datetime.now(timezone.utc), set_by=admin.email))
        db.delete(row)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{node_id}/availability/history",
            response_model=list[NodeAvailabilityEventRead])
def availability_history(
    node_id: int,
    limit: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """The latest changes, most recent first."""
    _check_node(node_id)
    return db.exec(
        select(NodeAvailabilityEvent)
        .where(NodeAvailabilityEvent.node_id == node_id)
        .order_by(NodeAvailabilityEvent.at.desc(),
                  NodeAvailabilityEvent.id.desc())
        .limit(limit)).all()
