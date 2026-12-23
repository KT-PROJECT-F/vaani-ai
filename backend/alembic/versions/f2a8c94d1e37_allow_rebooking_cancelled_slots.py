"""allow rebooking cancelled slots

Replace the unique constraint on bookings.slot_id with a partial unique index,
so a slot keeps at most one active booking but can be booked again after a
cancellation. See docs/adr/0003-partial-unique-index-for-bookings.md.

Revision ID: f2a8c94d1e37
Revises: c148893d65f5
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f2a8c94d1e37"
down_revision: str | None = "c148893d65f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "uq_bookings_active_slot_id"
ACTIVE_BOOKING_CONDITION = "status <> 'cancelled'"


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table(
            "bookings",
            naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
        ) as batch_op:
            batch_op.drop_constraint("uq_bookings_slot_id", type_="unique")
    else:
        op.drop_constraint("bookings_slot_id_key", "bookings", type_="unique")

    op.create_index(
        INDEX_NAME,
        "bookings",
        ["slot_id"],
        unique=True,
        postgresql_where=sa.text(ACTIVE_BOOKING_CONDITION),
        sqlite_where=sa.text(ACTIVE_BOOKING_CONDITION),
    )


def downgrade() -> None:
    duplicate_slots = op.get_bind().execute(
        sa.text("SELECT slot_id FROM bookings GROUP BY slot_id HAVING COUNT(*) > 1 LIMIT 5")
    )
    slot_ids = [row[0] for row in duplicate_slots]

    if slot_ids:
        raise RuntimeError(
            "Cannot downgrade: some slots have more than one booking "
            f"(for example slot ids {slot_ids}). Remove the cancelled duplicates first."
        )

    op.drop_index(INDEX_NAME, table_name="bookings")

    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table(
            "bookings",
            naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
        ) as batch_op:
            batch_op.create_unique_constraint("uq_bookings_slot_id", ["slot_id"])
    else:
        op.create_unique_constraint("bookings_slot_id_key", "bookings", ["slot_id"])
