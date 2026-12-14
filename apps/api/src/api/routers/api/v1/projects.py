"""Generate static sites from a description; list, read and download the results."""

import io
import urllib.parse
import uuid
import zipfile

from db.accessors import projects as projects_accessor
from db.models.projects import Project, ProjectFile
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from api.database import SessionDep
from api.generation import MAX_PROMPT_CHARS, MAX_STYLE_CHARS, GenerationError, generate_site

router = APIRouter()


class GenerateIn(BaseModel):
    """What the builder form sends: the description, and an optional visual style."""

    prompt: str = Field(min_length=10, max_length=MAX_PROMPT_CHARS)
    style: str = Field(default="", max_length=MAX_STYLE_CHARS)


class ProjectFileOut(BaseModel):
    path: str
    content: str


class ProjectOut(BaseModel):
    id: uuid.UUID
    title: str
    prompt: str
    created_at: str
    files: list[ProjectFileOut]


class ProjectSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    prompt: str
    created_at: str
    paths: list[str]


def _out(project: Project, files: list[ProjectFile]) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        title=project.title,
        prompt=project.prompt,
        created_at=project.created_at.isoformat(),
        files=[ProjectFileOut(path=file.path, content=file.content) for file in files],
    )


@router.post(
    "/generate",
    operation_id="generate_project",
    summary="Generate a static site from a description",
    responses={502: {"description": "The model failed or returned an unusable site"}},
)
async def generate_project(body: GenerateIn, session: SessionDep) -> ProjectOut:
    """One Mistral call builds the site; a validated one is stored and returned in full."""
    try:
        site = await generate_site(body.prompt, body.style)
    except GenerationError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    project = await projects_accessor.create_project(
        session, title=site.title, prompt=body.prompt, files=site.files
    )
    files = await projects_accessor.get_project_files(session, project.id)
    return _out(project, files)


@router.get("", operation_id="list_projects", summary="List every generated project")
async def list_projects(session: SessionDep) -> list[ProjectSummaryOut]:
    """Every project, newest first, with its file paths but not their contents."""
    projects = await projects_accessor.list_projects(session)
    summaries: list[ProjectSummaryOut] = []
    for project in projects:
        files = await projects_accessor.get_project_files(session, project.id)
        summaries.append(
            ProjectSummaryOut(
                id=project.id,
                title=project.title,
                prompt=project.prompt,
                created_at=project.created_at.isoformat(),
                paths=[file.path for file in files],
            )
        )
    return summaries


@router.get(
    "/{project_id}/zip",
    operation_id="download_project",
    summary="Download one project as a zip",
    response_class=Response,
)
async def download_project(project_id: uuid.UUID, session: SessionDep) -> Response:
    """The project's files zipped at the archive root; `index.html` sits at the top level."""
    project = await projects_accessor.get_project(session, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="پروژه‌ای با این شناسه پیدا نشد.")
    files = await projects_accessor.get_project_files(session, project.id)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            archive.writestr(file.path, file.content)
    ascii_name = "site.zip"
    utf8_name = urllib.parse.quote(f"{project.title[:40].strip() or 'site'}.zip")
    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={ascii_name}; filename*=UTF-8''{utf8_name}"},
    )


@router.get("/{project_id}", operation_id="get_project", summary="Read one project with its files")
async def get_project(project_id: uuid.UUID, session: SessionDep) -> ProjectOut:
    """One project and every file it holds; 404 when there is no such project."""
    project = await projects_accessor.get_project(session, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="پروژه‌ای با این شناسه پیدا نشد.")
    files = await projects_accessor.get_project_files(session, project.id)
    return _out(project, files)
