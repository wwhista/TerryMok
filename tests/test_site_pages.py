import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from terrymok.site_pages import install_information_pages


@pytest.mark.parametrize("route,title,detail", [
    ("/terms", "Demo terms", "historical English 20 Newsgroups"),
    ("/privacy", "Data policy", "local SQLite database"),
])
def test_information_pages_are_available_on_a_bare_app(route, title, detail):
    app = FastAPI()
    install_information_pages(app)
    with TestClient(app) as client:
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        assert response.headers["cache-control"] == "no-store"
        assert "set-cookie" not in response.headers
        assert f"<h1>{title}</h1>" in response.text
        assert detail in response.text
        assert 'href="/"' in response.text
        assert 'href="/terms"' in response.text
        assert 'href="/privacy"' in response.text


def test_information_requests_do_not_require_or_create_project_data(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = FastAPI()
    state = {"prediction_count": 7, "annotations": []}
    app.state.project_data = state
    install_information_pages(app)
    with TestClient(app) as client:
        for _ in range(2):
            assert client.get("/terms").status_code == 200
            assert client.get("/privacy").status_code == 200
        assert client.post("/privacy", json={"text": "not collected"}).status_code == 405
    assert app.state.project_data is state
    assert state == {"prediction_count": 7, "annotations": []}
    assert list(tmp_path.iterdir()) == []
