from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "20260622_0002"
down_revision = "20260622_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "user_sessions" not in tables:
        op.create_table(
            "user_sessions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("token_id", sa.String(length=64), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("user_agent", sa.String(length=300), nullable=False, server_default=""),
            sa.Column("ip_address", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("revoked_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.UniqueConstraint("token_id"),
        )
        op.create_index("ix_user_sessions_token_id", "user_sessions", ["token_id"])
        op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    if "video_assets" in tables:
        columns = {column["name"] for column in inspector.get_columns("video_assets")}
        if "bucket" not in columns:
            op.add_column("video_assets", sa.Column("bucket", sa.String(length=128), nullable=True))
        if "object_key" not in columns:
            op.add_column("video_assets", sa.Column("object_key", sa.String(length=500), nullable=True))
        if "etag" not in columns:
            op.add_column("video_assets", sa.Column("etag", sa.String(length=128), nullable=True))

        uniques = {constraint["name"] for constraint in inspector.get_unique_constraints("video_assets")}
        if "uq_video_assets_object_key" not in uniques:
            op.create_unique_constraint("uq_video_assets_object_key", "video_assets", ["object_key"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "video_assets" in tables:
        uniques = {constraint["name"] for constraint in inspector.get_unique_constraints("video_assets")}
        if "uq_video_assets_object_key" in uniques:
            op.drop_constraint("uq_video_assets_object_key", "video_assets", type_="unique")
        columns = {column["name"] for column in inspector.get_columns("video_assets")}
        for column_name in ("etag", "object_key", "bucket"):
            if column_name in columns:
                op.drop_column("video_assets", column_name)

    if "user_sessions" in tables:
        indexes = {index["name"] for index in inspector.get_indexes("user_sessions")}
        if "ix_user_sessions_user_id" in indexes:
            op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
        if "ix_user_sessions_token_id" in indexes:
            op.drop_index("ix_user_sessions_token_id", table_name="user_sessions")
        op.drop_table("user_sessions")
