"""The projects baseline: one project per generation, with its files.

Revision ID: projects_baseline
Revises:
Create Date: 2025-01-01

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "projects_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = "projects"
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project")),
    )
    op.create_index(op.f("ix_project_created_at"), "project", ["created_at"], unique=False)
    op.create_table(
        "project_file",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"], ["project.id"], name=op.f("fk_project_file_project_id_project")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_file")),
    )
    op.create_index(op.f("ix_project_file_project_id"), "project_file", ["project_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_project_file_project_id"), table_name="project_file")
    op.drop_table("project_file")
    op.drop_index(op.f("ix_project_created_at"), table_name="project")
    op.drop_table("project")
