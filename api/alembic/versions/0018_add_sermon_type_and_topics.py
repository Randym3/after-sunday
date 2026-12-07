"""add sermon content type, topics and analysis stamp

Revision ID: 0018_add_sermon_type_and_topics
Revises: 0017_create_follow_up_sends
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0018_add_sermon_type_and_topics"
down_revision: Union[str, None] = "0017_create_follow_up_sends"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sermons", sa.Column("content_type", sa.String(20), nullable=True))
    op.add_column("sermons", sa.Column("topics", sa.JSON(), nullable=True))
    op.add_column(
        "sermons",
        sa.Column("content_analyzed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("sermons", "content_analyzed_at")
    op.drop_column("sermons", "topics")
    op.drop_column("sermons", "content_type")
