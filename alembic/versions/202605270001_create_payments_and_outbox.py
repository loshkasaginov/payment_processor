"""create payments and outbox

Revision ID: 202605270001
Revises:
Create Date: 2026-05-27
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "202605270001"
down_revision = None
branch_labels = None
depends_on = None


# Важно:
# create_type=False запрещает SQLAlchemy автоматически делать CREATE TYPE
# внутри op.create_table(...).
# Enum-типы мы создаём вручную через .create(..., checkfirst=True).
currency_enum = postgresql.ENUM(
    "RUB",
    "USD",
    "EUR",
    name="currency_enum",
    create_type=False,
)

payment_status_enum = postgresql.ENUM(
    "pending",
    "succeeded",
    "failed",
    name="payment_status_enum",
    create_type=False,
)

outbox_status_enum = postgresql.ENUM(
    "pending",
    "published",
    "failed",
    name="outbox_status_enum",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()

    currency_enum.create(bind, checkfirst=True)
    payment_status_enum.create(bind, checkfirst=True)
    outbox_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "payments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "amount",
            sa.Numeric(12, 2),
            nullable=False,
        ),
        sa.Column(
            "currency",
            currency_enum,
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.String(length=512),
            nullable=False,
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "status",
            payment_status_enum,
            nullable=False,
        ),
        sa.Column(
            "idempotency_key",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "webhook_url",
            sa.String(length=2048),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "webhook_sent_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.UniqueConstraint(
            "idempotency_key",
            name="uq_payments_idempotency_key",
        ),
    )

    op.create_index(
        "ix_payments_status",
        "payments",
        ["status"],
    )

    op.create_table(
        "outbox",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "event_type",
            sa.String(length=128),
            nullable=False,
        ),
        sa.Column(
            "aggregate_type",
            sa.String(length=128),
            nullable=False,
        ),
        sa.Column(
            "aggregate_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "status",
            outbox_status_enum,
            nullable=False,
        ),
        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_outbox_aggregate_id",
        "outbox",
        ["aggregate_id"],
    )

    op.create_index(
        "ix_outbox_status",
        "outbox",
        ["status"],
    )

    op.create_index(
        "ix_outbox_next_attempt_at",
        "outbox",
        ["next_attempt_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_outbox_next_attempt_at",
        table_name="outbox",
    )

    op.drop_index(
        "ix_outbox_status",
        table_name="outbox",
    )

    op.drop_index(
        "ix_outbox_aggregate_id",
        table_name="outbox",
    )

    op.drop_table("outbox")

    op.drop_index(
        "ix_payments_status",
        table_name="payments",
    )

    op.drop_table("payments")

    bind = op.get_bind()

    outbox_status_enum.drop(bind, checkfirst=True)
    payment_status_enum.drop(bind, checkfirst=True)
    currency_enum.drop(bind, checkfirst=True)