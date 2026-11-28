from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

import app as reviews_app

client = TestClient(reviews_app.app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_sync_rejects_invalid_secret(monkeypatch):
    monkeypatch.setenv("API_SECRET", "my-secret")
    res = client.post("/reviews/sync-and-reply", headers={"X-Api-Secret": "wrong"})
    assert res.status_code == 403


def test_sync_creates_review_draft_and_requires_explicit_publish(tmp_path, monkeypatch):
    monkeypatch.setenv("API_SECRET", "my-secret")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("GOOGLE_BUSINESS_ACCOUNT_ID", "acc-1")
    monkeypatch.setenv("GOOGLE_BUSINESS_LOCATION_ID", "loc-1")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "reviews.db"))
    fake_reviews = [
        {"reviewId": "rev-1", "reviewer": {"displayName": "Mateo"}, "starRating": "FIVE", "comment": "Excelente servicio!"},
        {"reviewId": "rev-2", "reviewer": {"displayName": "Sarah"}, "starRating": "FOUR", "comment": "Great food", "reviewReply": {"comment": "Already replied"}},
    ]
    mock_ai_resp = MagicMock(choices=[MagicMock(message=MagicMock(content="¡Gracias Mateo!"))])
    with (
        patch("app.get_google_access_token", return_value="fake-token"),
        patch("app.httpx.get") as mock_get,
        patch("app.httpx.put") as mock_put,
        patch("app.OpenAI") as mock_openai,
    ):
        mock_get.return_value.json.return_value = {"reviews": fake_reviews}
        mock_get.return_value.raise_for_status.return_value = None
        mock_put.return_value.json.return_value = {"comment": "¡Gracias Mateo!"}
        mock_put.return_value.raise_for_status.return_value = None
        mock_openai.return_value.chat.completions.create.return_value = mock_ai_resp

        drafted = client.post("/reviews/sync-and-reply", headers={"X-Api-Secret": "my-secret"})
        assert drafted.status_code == 200
        assert drafted.json()["drafted_count"] == 1
        assert drafted.json()["published_count"] == 0
        mock_put.assert_not_called()

        published = client.post("/reviews/rev-1/publish", headers={"X-Api-Secret": "my-secret"})
        assert published.status_code == 200
        assert published.json()["status"] == "published"
        mock_put.assert_called_once()

        repeated = client.post("/reviews/rev-1/publish", headers={"X-Api-Secret": "my-secret"})
        assert repeated.status_code == 200
        assert repeated.json()["status"] == "already_published"
        mock_put.assert_called_once()


def test_sync_rejects_missing_admin_secret(monkeypatch):
    monkeypatch.delenv("API_SECRET", raising=False)
    res = client.post("/reviews/sync-and-reply")
    assert res.status_code == 500
    assert res.json()["detail"] == "API_SECRET is not configured"


def test_fetch_google_reviews_follows_all_pages():
    settings = {"account_id": "acc-1", "location_id": "loc-1"}
    first = MagicMock()
    first.json.return_value = {"reviews": [{"reviewId": "1"}], "nextPageToken": "page-2"}
    first.raise_for_status.return_value = None
    second = MagicMock()
    second.json.return_value = {"reviews": [{"reviewId": "2"}]}
    second.raise_for_status.return_value = None
    with patch("app.get_google_access_token", return_value="token"), patch(
        "app.httpx.get", side_effect=[first, second]
    ) as get:
        reviews = reviews_app.fetch_google_reviews(settings)
    assert [item["reviewId"] for item in reviews] == ["1", "2"]
    assert get.call_count == 2



def test_startup_refuses_missing_admin_secret(monkeypatch):
    import pytest
    monkeypatch.delenv("API_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="API_SECRET is required"):
        reviews_app.validate_required_secrets()


def test_draft_endpoint_requires_api_secret(monkeypatch):
    monkeypatch.setenv("API_SECRET", "my-secret")
    res = client.post(
        "/reviews/draft",
        json={"business_name":"Demo","reviewer_name":"A","rating":5,"comment":"Good"},
    )
    assert res.status_code == 403
