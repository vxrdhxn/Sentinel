import gzip
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.website import serve_website

PAGE = '<div id="root"></div>'
SCRIPT = "console.log('sentinel')"


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    website = tmp_path / "website"
    (website / "assets").mkdir(parents=True)
    (website / "index.html").write_text(PAGE)
    (website / "robots.txt").write_text("User-agent: *")
    (website / "assets" / "app-1a2b.js").write_text(SCRIPT)
    (website / "assets" / "app-1a2b.js.gz").write_bytes(gzip.compress(SCRIPT.encode()))
    (tmp_path / "private.txt").write_text("outside the website")
    return website


@pytest.fixture
def client(directory: Path) -> TestClient:
    app = FastAPI()

    @app.get("/api/v1/things")
    def things() -> list[str]:
        return ["a thing"]

    serve_website(app, str(directory))
    return TestClient(app)


@pytest.mark.parametrize("path", ["/", "/findings", "/scans/42", "/welcome/"])
def test_pages_of_the_app_get_the_index_page(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    assert response.text == PAGE
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"


def test_files_are_served_as_they_are(client: TestClient) -> None:
    response = client.get("/robots.txt")

    assert response.text == "User-agent: *"
    assert response.headers["cache-control"] == "no-cache"


def test_assets_are_compressed_and_cached_for_a_year(client: TestClient) -> None:
    response = client.get("/assets/app-1a2b.js", headers={"Accept-Encoding": "gzip, br"})

    assert response.text == SCRIPT
    assert response.headers["content-encoding"] == "gzip"
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["vary"] == "Accept-Encoding"
    assert "immutable" in response.headers["cache-control"]


def test_browsers_that_do_not_accept_gzip_get_the_plain_file(client: TestClient) -> None:
    response = client.get("/assets/app-1a2b.js", headers={"Accept-Encoding": "identity"})

    assert response.text == SCRIPT
    assert "content-encoding" not in response.headers
    assert response.headers["vary"] == "Accept-Encoding"


def test_an_unchanged_file_is_not_sent_again(client: TestClient) -> None:
    first = client.get("/assets/app-1a2b.js")
    again = client.get("/assets/app-1a2b.js", headers={"If-None-Match": first.headers["etag"]})

    assert again.status_code == 304
    assert again.content == b""


def test_the_api_still_answers_for_itself(client: TestClient) -> None:
    assert client.get("/api/v1/things").json() == ["a thing"]
    assert client.post("/api/v1/things").status_code == 405

    for path in ("/api", "/api/v1/nothing", "/assets/old-build.js"):
        missing = client.get(path)
        assert missing.status_code == 404
        assert missing.json() == {"detail": "Not Found"}
    assert client.post("/findings").status_code == 404


@pytest.mark.parametrize("path", ["/%2e%2e/private.txt", "/assets/%2e%2e/%2e%2e/private.txt"])
def test_files_outside_the_directory_stay_private(client: TestClient, path: str) -> None:
    assert "outside the website" not in client.get(path).text


def test_without_a_directory_there_is_no_website() -> None:
    app = FastAPI()
    serve_website(app, "")

    assert TestClient(app).get("/").status_code == 404


def test_a_directory_without_the_app_stops_the_start(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="index.html"):
        serve_website(FastAPI(), str(tmp_path))
