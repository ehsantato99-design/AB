import io
import zipfile

import pytest
from api.database import get_session
from api.generation import GenerationError, SiteFiles
from conftest import build_app
from db.accessors import projects as projects_accessor
from db.models.projects import Project, ProjectFile
from fastapi.testclient import TestClient


async def _no_session():
    yield None


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    app = build_app()
    app.dependency_overrides[get_session] = _no_session
    return TestClient(app)


def _project(title: str = "سایت من", prompt: str = "یک سایت معرفی") -> Project:
    return Project(title=title, prompt=prompt)


def _files(project: Project) -> list[ProjectFile]:
    return [
        ProjectFile(project_id=project.id, path="index.html", content="<html><body>سلام</body></html>"),
        ProjectFile(project_id=project.id, path="style.css", content="body{}"),
        ProjectFile(project_id=project.id, path="script.js", content="console.log(1)"),
    ]


def _stub_generation(monkeypatch: pytest.MonkeyPatch, site: SiteFiles) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    async def fake_generate(prompt: str, style: str) -> SiteFiles:
        calls.append((prompt, style))
        return site

    monkeypatch.setattr("api.routers.api.v1.projects.generate_site", fake_generate)
    return calls


def _stub_storage(monkeypatch: pytest.MonkeyPatch, project: Project, files: list[ProjectFile]) -> dict[str, list]:
    seen: dict[str, list] = {}

    async def fake_create(session, *, title: str, prompt: str, files: list[tuple[str, str]]):
        seen["files"] = files
        seen["title"] = title
        seen["prompt"] = prompt
        return project

    async def fake_get_files(session, project_id):
        return files

    async def fake_list(session):
        return [project]

    async def fake_get(session, project_id):
        return project

    monkeypatch.setattr(projects_accessor, "create_project", fake_create)
    monkeypatch.setattr(projects_accessor, "get_project_files", fake_get_files)
    monkeypatch.setattr(projects_accessor, "list_projects", fake_list)
    monkeypatch.setattr(projects_accessor, "get_project", fake_get)
    return seen


def test_generate_stores_and_returns_the_site(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    project = _project()
    files = _files(project)
    seen = _stub_storage(monkeypatch, project, files)
    calls = _stub_generation(
        monkeypatch, SiteFiles(title="سایت من", files=[(file.path, file.content) for file in files])
    )

    res = client.post("/api/v1/projects/generate", json={"prompt": "یک سایت معرفی برای رستوران", "style": "مینیمال"})

    assert res.status_code == 200
    data = res.json()
    assert data["title"] == "سایت من"
    assert [file["path"] for file in data["files"]] == ["index.html", "style.css", "script.js"]
    assert seen["title"] == "سایت من"
    assert calls == [("یک سایت معرفی برای رستوران", "مینیمال")]


def test_generate_passes_the_style_through_as_empty(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    project = _project()
    seen = _stub_storage(monkeypatch, project, _files(project))
    calls = _stub_generation(monkeypatch, SiteFiles(title="t", files=[("index.html", "<html></html>")]))

    res = client.post("/api/v1/projects/generate", json={"prompt": "یک سایت ساده"})

    assert res.status_code == 200
    assert seen["prompt"] == "یک سایت ساده"
    assert calls == [("یک سایت ساده", "")]


def test_a_failed_generation_answers_502_with_the_model_s_message(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub_storage(monkeypatch, _project(), _files(_project()))

    async def fake_generate(prompt: str, style: str) -> SiteFiles:
        raise GenerationError("پاسخ مدل JSON معتبر نبود.")

    monkeypatch.setattr("api.routers.api.v1.projects.generate_site", fake_generate)

    res = client.post("/api/v1/projects/generate", json={"prompt": "یک سایت ساده"})

    assert res.status_code == 502
    assert "JSON" in res.json()["detail"]


def test_list_answers_summaries_with_paths_not_contents(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project()
    _stub_storage(monkeypatch, project, _files(project))

    res = client.get("/api/v1/projects")

    assert res.status_code == 200
    (summary,) = res.json()
    assert summary["title"] == "سایت من"
    assert summary["paths"] == ["index.html", "style.css", "script.js"]
    assert "files" not in summary


def test_get_returns_the_full_project(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    project = _project()
    _stub_storage(monkeypatch, project, _files(project))

    res = client.get(f"/api/v1/projects/{project.id}")

    assert res.status_code == 200
    assert [file["path"] for file in res.json()["files"]] == ["index.html", "style.css", "script.js"]


def test_a_missing_project_answers_404(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get(session, project_id):
        return None

    async def fake_get_files(session, project_id):
        return []

    monkeypatch.setattr(projects_accessor, "get_project", fake_get)
    monkeypatch.setattr(projects_accessor, "get_project_files", fake_get_files)

    assert client.get("/api/v1/projects/00000000-0000-0000-0000-000000000000").status_code == 404


def test_the_zip_holds_the_files_at_the_root(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    project = _project(title="فروشگاه")
    _stub_storage(monkeypatch, project, _files(project))

    res = client.get(f"/api/v1/projects/{project.id}/zip")

    assert res.status_code == 200
    assert res.headers["content-type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(res.content))
    assert archive.namelist() == ["index.html", "style.css", "script.js"]
    assert archive.read("style.css").decode("utf-8") == "body{}"


def test_the_zip_of_a_missing_project_answers_404(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get(session, project_id):
        return None

    monkeypatch.setattr(projects_accessor, "get_project", fake_get)

    assert client.get("/api/v1/projects/00000000-0000-0000-0000-000000000000/zip").status_code == 404
