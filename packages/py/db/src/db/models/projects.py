"""The projects the builder generates, one row per run, with the files it produced."""

import datetime
import uuid

from sqlalchemy import Column, DateTime, Index, Text
from sqlmodel import Field, SQLModel


class Project(SQLModel, table=True):
    """One generated site: what the user asked for and the title the model gave it."""

    __tablename__ = "project"
    __table_args__ = (Index("ix_project_created_at", "created_at"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    title: str = Field(nullable=False)
    prompt: str = Field(sa_column=Column(Text, nullable=False))
    created_at: datetime.datetime = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class ProjectFile(SQLModel, table=True):
    """One file of a generated site, addressed by its path inside the project."""

    __tablename__ = "project_file"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", nullable=False, index=True)
    path: str = Field(nullable=False)
    content: str = Field(sa_column=Column(Text, nullable=False))
