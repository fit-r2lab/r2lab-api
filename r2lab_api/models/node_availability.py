from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class NodeAvailability(SQLModel, table=True):
    """
    the current availability of a node, by slot number (1..N);
    a node with no row is deemed available ('ok')
    """
    __tablename__ = "node_availability"

    node_id: int = Field(primary_key=True)
    status: str                                 # "ok" or "ko"
    reason: Optional[str] = Field(default=None)
    # time of the last change of status
    since: datetime = Field(default_factory=_now)
    set_by: Optional[str] = Field(default=None)


class NodeAvailabilityEvent(SQLModel, table=True):
    """
    one line per change, so we can tell why a node was down last week
    """
    __tablename__ = "node_availability_event"

    id: int | None = Field(default=None, primary_key=True)
    node_id: int = Field(index=True)
    status: str
    reason: Optional[str] = Field(default=None)
    at: datetime = Field(default_factory=_now)
    set_by: Optional[str] = Field(default=None)
