"""add addresses ratings and manual tickets

Revision ID: c148893d65f5
Revises: 41ec57aa460f
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c148893d65f5"
down_revision: str | None = "41ec57aa460f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "addresses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=20), nullable=False),
        sa.Column("line1", sa.String(length=255), nullable=False),
        sa.Column("area", sa.String(length=120), nullable=False),
        sa.Column("city", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "city IN ('Hyderabad', 'Vijayawada', 'Guntur', 'Visakhapatnam', 'Tirupati')",
            name="ck_addresses_supported_city",
        ),
        sa.CheckConstraint(
            "label IN ('home', 'work', 'other')",
            name="ck_addresses_label",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_addresses_user_id"),
        "addresses",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "manual_tickets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('open', 'resolved')",
            name="ck_manual_tickets_status",
        ),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_manual_tickets_session_id"),
        "manual_tickets",
        ["session_id"],
        unique=False,
    )

    op.create_table(
        "ratings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "stars >= 1 AND stars <= 5",
            name="ck_ratings_stars_range",
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booking_id", name="uq_ratings_booking_id"),
    )


def downgrade() -> None:
    op.drop_table("ratings")
    op.drop_index(
        op.f("ix_manual_tickets_session_id"),
        table_name="manual_tickets",
    )
    op.drop_table("manual_tickets")
    op.drop_index(
        op.f("ix_addresses_user_id"),
        table_name="addresses",
    )
    op.drop_table("addresses")
