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
