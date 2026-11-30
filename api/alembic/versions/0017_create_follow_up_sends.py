"""replace campaign delivery with follow-up sends

Revision ID: 0017_create_follow_up_sends
Revises: 0016_create_sermon_chunks
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0017_create_follow_up_sends"
down_revision: Union[str, None] = "0016_create_sermon_chunks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "follow_up_sends",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "sermon_id",
            sa.Uuid(),
            sa.ForeignKey("sermons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("audience", sa.String(20), nullable=False),
        sa.Column("recipients", sa.JSON(), nullable=False),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("send_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="scheduled"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("failed_recipients", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index(
        "ix_follow_up_sends_created_by_user_id",
        "follow_up_sends",
        ["created_by_user_id"],
    )
    op.create_index("ix_follow_up_sends_sermon_id", "follow_up_sends", ["sermon_id"])
    op.create_index("ix_follow_up_sends_send_at", "follow_up_sends", ["send_at"])
    op.create_index(
        "ix_follow_up_sends_status_send_at",
        "follow_up_sends",
        ["status", "send_at"],
    )

    op.drop_table("campaign_members")
    op.drop_index("ix_campaigns_sermon_id", table_name="campaigns")
    op.drop_index("ix_campaigns_send_at", table_name="campaigns")
    op.drop_index("ix_campaigns_created_by_user_id", table_name="campaigns")
    op.drop_table("campaigns")


def downgrade() -> None:
    op.create_table(
        "campaigns",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("subject", sa.String(300)),
        sa.Column("body", sa.Text()),
        sa.Column("recipient_source", sa.String(20), nullable=False),
        sa.Column("group_id", sa.Uuid(), sa.ForeignKey("groups.id", ondelete="SET NULL")),
        sa.Column("sermon_id", sa.Uuid(), sa.ForeignKey("sermons.id", ondelete="SET NULL")),
        sa.Column("send_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_campaigns_created_by_user_id", "campaigns", ["created_by_user_id"])
    op.create_index("ix_campaigns_sermon_id", "campaigns", ["sermon_id"])
    op.create_index("ix_campaigns_send_at", "campaigns", ["send_at"])
    op.create_table(
        "campaign_members",
        sa.Column("campaign_id", sa.Uuid(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("member_id", sa.Uuid(), sa.ForeignKey("members.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_campaign_members_member_id", "campaign_members", ["member_id"])

    op.drop_index("ix_follow_up_sends_status_send_at", table_name="follow_up_sends")
    op.drop_index("ix_follow_up_sends_send_at", table_name="follow_up_sends")
    op.drop_index("ix_follow_up_sends_sermon_id", table_name="follow_up_sends")
    op.drop_index("ix_follow_up_sends_created_by_user_id", table_name="follow_up_sends")
    op.drop_table("follow_up_sends")
