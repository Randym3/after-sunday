"""create sermon_chunks for the archive embedding index

Revision ID: 0016_create_sermon_chunks
Revises: 0015_add_sermon_youtube_title
Create Date: 2026-09-18
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

from app.models.sermon_chunk import EMBEDDING_DIMENSIONS

revision = "0016_create_sermon_chunks"
down_revision = "0015_add_sermon_youtube_title"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "sermon_chunks",
        sa.Column(
            "sermon_id",
            sa.Uuid(),
            sa.ForeignKey("sermons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("embedding_model", sa.String(length=200), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIMENSIONS), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("sermon_id", "chunk_index"),
    )
    op.create_index(
        "ix_sermon_chunks_sermon_id", "sermon_chunks", ["sermon_id"]
    )
    # Headroom only; a seq scan is also instant at this scale.
    op.create_index(
        "ix_sermon_chunks_embedding",
        "sermon_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index(
        "ix_sermon_chunks_fts",
        "sermon_chunks",
        [sa.text("to_tsvector('english', content)")],
        postgresql_using="gin",
    )
    # Dirty tracking: when the transcript changes these are cleared, and the
    # backfill sweep / inline hooks re-embed. Also proves a model change.
    op.add_column(
        "sermons",
        sa.Column("transcript_embedded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "sermons",
        sa.Column("transcript_embedded_model", sa.String(length=200), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("sermons", "transcript_embedded_model")
    op.drop_column("sermons", "transcript_embedded_at")
    op.drop_table("sermon_chunks")
