"""Reading and writing generated projects; the only place their tables are queried."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.projects import Project, ProjectFile

FILE_ORDER = ("index.html", "style.css", "script.js")


async def create_project(
    session: AsyncSession, *, title: str, prompt: str, files: list[tuple[str, str]]
) -> Project:
    """Insert one project and its files, ordered as FILE_ORDER lists them, and return it."""
    project = Project(title=title, prompt=prompt)
    session.add(project)
    rank = {path: rank for rank, path in enumerate(FILE_ORDER)}
    session.add_all(
        ProjectFile(project_id=project.id, path=path, content=content)
        for path, content in sorted(files, key=lambda file: rank.get(file[0], len(rank)))
    )
    await session.commit()
    await session.refresh(project)
    return project


async def list_projects(session: AsyncSession) -> list[Project]:
    """Every project, newest first."""
    result = await session.execute(select(Project).order_by(Project.created_at.desc(), Project.id))
    return list(result.scalars())


async def get_project(session: AsyncSession, project_id: uuid.UUID) -> Project | None:
    """The project with this id, or None."""
    return await session.get(Project, project_id)


async def get_project_files(session: AsyncSession, project_id: uuid.UUID) -> list[ProjectFile]:
    """The files of one project, in FILE_ORDER, unknown paths last."""
    result = await session.execute(
        select(ProjectFile).where(ProjectFile.project_id == project_id)
    )
    rank = {path: rank for rank, path in enumerate(FILE_ORDER)}
    return sorted(result.scalars(), key=lambda file: (rank.get(file.path, len(rank)), file.path))
