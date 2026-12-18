"""allow rebooking cancelled slots

Revision ID: f2a8c94d1e37
Revises: c148893d65f5
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f2a8c94d1e37"
down_revision: str | None = "c148893d65f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table(
            "bookings",
            naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
        ) as batch_op:
            batch_op.drop_constraint("uq_bookings_slot_id", type_="unique")
    else:
        op.drop_constraint("bookings_slot_id_key", "bookings", type_="unique")


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table(
            "bookings",
            naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
        ) as batch_op:
            batch_op.create_unique_constraint("uq_bookings_slot_id", ["slot_id"])
    else:
        op.create_unique_constraint("bookings_slot_id_key", "bookings", ["slot_id"])
