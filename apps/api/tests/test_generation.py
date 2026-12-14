import json

import pytest
from api.generation import GenerationError, parse_site, validate_site


def site_json(*, title: str = "سایت من", html: str | None = None, css: str = "body{}", js: str = "console.log(1)") -> str:
    files = [
        {"path": "index.html", "content": html if html is not None else "<!DOCTYPE html><html lang=\"fa\"><body>سلام</body></html>"},
        {"path": "style.css", "content": css},
        {"path": "script.js", "content": js},
    ]
    return json.dumps({"title": title, "files": files})


def test_a_well_formed_answer_keeps_every_file_in_order() -> None:
    site = parse_site(site_json())

    assert site.title == "سایت من"
    assert [path for path, _ in site.files] == ["index.html", "style.css", "script.js"]


def test_a_fenced_answer_parses() -> None:
    assert parse_site(f"```json\n{site_json()}\n```").title == "سایت من"


def test_files_off_the_allowlist_and_empty_ones_are_dropped() -> None:
    payload = {
        "title": "t",
        "files": [
            {"path": "index.html", "content": "<html><body>x</body></html>"},
            {"path": "style.css", "content": "  "},
            {"path": "../etc/passwd", "content": "root"},
            {"path": "notes.txt", "content": "hi"},
        ],
    }

    site = validate_site(payload)

    assert [path for path, _ in site.files] == ["index.html"]


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param("[]", id="not_an_object"),
        pytest.param({}, id="no_title"),
        pytest.param({"title": "  "}, id="blank_title"),
        pytest.param({"title": "t"}, id="no_files"),
        pytest.param({"title": "t", "files": []}, id="empty_files"),
        pytest.param({"title": "t", "files": [{"path": "style.css", "content": "body{}"}]}, id="no_index_html"),
        pytest.param({"title": "t", "files": [{"path": "index.html", "content": "just text"}]}, id="not_html"),
        pytest.param(
            {"title": "t", "files": [{"path": "index.html", "content": "<html><script src=\"https://x.js\"></script></html>"}]},
            id="remote_script",
        ),
        pytest.param(
            {"title": "t", "files": [{"path": "index.html", "content": "<html><link href=\"//cdn.example/f.css\"></html>"}]},
            id="protocol_relative_css",
        ),
        pytest.param("not json at all", id="not_json"),
    ],
)
def test_an_unusable_answer_is_refused_with_a_message(payload: object) -> None:
    with pytest.raises(GenerationError) as error:
        validate_site(payload)

    assert str(error.value)


def test_an_oversized_file_is_refused() -> None:
    from api.generation import MAX_FILE_BYTES

    with pytest.raises(GenerationError):
        validate_site(
            {
                "title": "t",
                "files": [{"path": "index.html", "content": "<html>" + "x" * (MAX_FILE_BYTES + 1) + "</html>"}],
            }
        )
