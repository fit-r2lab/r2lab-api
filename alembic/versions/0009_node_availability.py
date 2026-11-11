"""node availability and its history

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "node_availability",
        sa.Column("node_id", sa.Integer, primary_key=True),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("reason", sa.String, nullable=True),
        sa.Column("since", sa.DateTime(timezone=True), nullable=False),
        sa.Column("set_by", sa.String, nullable=True),
    )
    op.create_table(
        "node_availability_event",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("node_id", sa.Integer, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("reason", sa.String, nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("set_by", sa.String, nullable=True),
    )
    op.create_index("ix_node_availability_event_node_id",
                    "node_availability_event", ["node_id"])


def downgrade() -> None:
    op.drop_index("ix_node_availability_event_node_id",
                  table_name="node_availability_event")
    op.drop_table("node_availability_event")
    op.drop_table("node_availability")
