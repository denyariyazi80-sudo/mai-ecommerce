from fastapi.testclient import TestClient

def _buyer(client: TestClient):
    response = client.post("/api/v1/auth/register", json={
        "email": "game-player@example.com", "full_name": "Game Player",
        "password": "strong-password-123",
    })
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

def test_daily_game_awards_points_and_cannot_be_replayed(client: TestClient):
    headers = _buyer(client)
    first = client.post("/api/v1/games/scratch/play", headers=headers)
    assert first.status_code == 200
    assert first.json()["points_awarded"] in (0, 5, 10, 20)
    second = client.post("/api/v1/games/scratch/play", headers=headers)
    assert second.status_code == 409
    status = client.get("/api/v1/games/me", headers=headers)
    assert status.status_code == 200
    assert next(game for game in status.json()["games"] if game["game_type"] == "scratch")["played_today"]

def test_daily_quiz_answer_is_server_scored_and_single_use(client: TestClient):
    headers = _buyer(client)
    result = client.post("/api/v1/games/quiz/answer", headers=headers, json={"answer": "Bandung"})
    assert result.status_code == 200
    assert result.json()["points_awarded"] == 15
    assert client.post("/api/v1/games/quiz/answer", headers=headers, json={"answer": "Bandung"}).status_code == 409


def test_leaderboard_returns_masked_names_and_points(client: TestClient):
    headers = _buyer(client)
    played = client.post("/api/v1/games/quiz/answer", headers=headers, json={"answer": "Bandung"})
    assert played.status_code == 200
    board = client.get("/api/v1/games/leaderboard", headers=headers)
    assert board.status_code == 200
    assert board.json()[0]["is_me"] is True
    assert board.json()[0]["points"] == 15
    assert "•••" in board.json()[0]["display_name"]


def test_game_campaign_admin_routes_are_protected(client: TestClient):
    headers = _buyer(client)
    assert client.get("/api/v1/games/admin/campaigns", headers=headers).status_code == 403
    assert client.post("/api/v1/games/admin/campaigns", headers=headers, json={
        "title": "Quiz Mingguan", "game_type": "quiz",
        "question": "Ibu kota Jawa Barat?", "answer": "Bandung",
    }).status_code == 403

def test_active_campaign_endpoint_never_exposes_quiz_answer(client: TestClient):
    headers = _buyer(client)
    response = client.get("/api/v1/games/campaigns/active", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert all("answer" not in item for item in response.json())
