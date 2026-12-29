import sqlite3

import pytest

import web_editor
from db_schema import ensure_schema


TRACKS = "/api/episodes/412/tracks"


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "tracks.sqlite"
    monkeypatch.setattr(web_editor, "get_db_path", lambda: str(db))
    conn = sqlite3.connect(db)
    ensure_schema(conn)
    conn.close()

    client = web_editor.app.test_client()
    for offset in (0, 600):
        response = client.post(TRACKS, json={
            "uniqueId": "song", "title": "Original", "startTimeSeconds": offset,
        })
        assert response.status_code == 201
    return client


def test_edit_second_play(client):
    first, second = client.get(TRACKS).json["tracks"]
    second["title"] = "Edited"
    response = client.put(f"{TRACKS}/{second['id']}", json=second)
    assert response.status_code == 200

    original, edited = client.get(TRACKS).json["tracks"]
    assert original == first
    assert edited["title"] == "Edited"
    assert edited["uniqueId"] == "song"


def test_delete_second_play(client):
    first, second = client.get(TRACKS).json["tracks"]
    response = client.delete(f"{TRACKS}/{second['id']}")
    assert response.status_code == 200
    assert client.get(TRACKS).json["tracks"] == [first]


def test_edit_and_delete_stay_in_episode(client):
    tracks = client.get(TRACKS).json["tracks"]
    url = f"/api/episodes/413/tracks/{tracks[0]['id']}"
    client.put(url, json=tracks[1])
    assert client.get(TRACKS).json["tracks"] == tracks
    client.delete(url)
    assert client.get(TRACKS).json["tracks"] == tracks
