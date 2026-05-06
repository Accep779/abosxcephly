"""
Alembic migration: Add retention audit table and optimize agent_thoughts indexes.

This migration:
1. Creates retention_audit table for ThoughtRetentionWorkflow logs
2. Adds GIN index on agent_thoughts.message (JSONB) for semantic search
3. Adds B-tree index on (tenant_id, agent_name, created_at) for common queries

Run with: alembic upgrade head
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text


revision = "004_add_retention_and_indexes"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create retention_audit table
    op.create_table(
        "retention_audit",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.String(255), nullable=False, index=True),
        sa.Column("thoughts_archived", sa.Integer(), nullable=False),
        sa.Column("thoughts_deleted", sa.Integer(), nullable=False),
        sa.Column("s3_path", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column(
            "archived_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
    )

    # GIN index on message (JSONB) for semantic search on agent_thoughts
    op.execute("""
        CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_agent_thoughts_message_gin
        ON agent_thoughts USING GIN (message)
    """)

    # B-tree index on tenant_id, agent_name, created_at for common query patterns
    op.create_index(
        "idx_agent_thoughts_tenant_agent_created",
        "agent_thoughts",
        ["tenant_id", "agent_name", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_agent_thoughts_tenant_agent_created", "agent_thoughts")
    op.execute("DROP INDEX IF EXISTS idx_agent_thoughts_message_gin")
    op.drop_table("retention_audit")
