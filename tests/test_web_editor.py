import sqlite3

import pytest

import web_editor
from db_schema import ensure_schema

EPISODE = 412
TRACKS = f"/api/episodes/{EPISODE}/tracks"


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "trackupdate.sqlite"
    monkeypatch.setattr(web_editor, "get_db_path", lambda: str(db))
    conn = sqlite3.connect(db)
    ensure_schema(conn)
    conn.close()
    return web_editor.app.test_client()


def add(client, url=TRACKS, **fields):
    response = client.post(url, json={"startTimeSeconds": 0, **fields})
    assert response.status_code == 201


@pytest.fixture
def repeated(client):
    """The same song (same uniqueId) played twice with another track between."""
    add(client, uniqueId="song", title="Song", startTimeSeconds=0,
        artworkUrl="http://art/song.jpg")
    add(client, uniqueId="other", title="Other", startTimeSeconds=300)
    add(client, uniqueId="song", title="Song", startTimeSeconds=600,
        artworkUrl="http://art/song.jpg")
    return client


def tracks(client, url=TRACKS):
    return client.get(url).json["tracks"]


def test_every_play_gets_its_own_id(repeated):
    ids = [t["id"] for t in tracks(repeated)]
    assert len(set(ids)) == 3


def test_deleting_one_play_keeps_the_other(repeated):
    first, other, second = tracks(repeated)
    assert repeated.delete(f"{TRACKS}/{second['id']}").status_code == 200
    assert tracks(repeated) == [first, other]


def test_editing_one_play_leaves_the_other_alone(repeated):
    first, other, second = tracks(repeated)
    edit = {**second, "title": "Song (live)", "startTimeSeconds": 650}
    assert repeated.put(f"{TRACKS}/{second['id']}", json=edit).status_code == 200

    now_first, now_other, now_second = tracks(repeated)
    assert now_first == first
    assert now_other == other
    assert now_second["title"] == "Song (live)"
    assert now_second["startTimeSeconds"] == 650
    assert now_second["uniqueId"] == "song"
    assert now_second["artworkUrl"] == "http://art/song.jpg"


def test_track_without_unique_id_is_addressable(client):
    add(client, title="Untagged")
    (track,) = tracks(client)
    assert track["uniqueId"] is None
    edit = {**track, "title": "Tagged"}
    assert client.put(f"{TRACKS}/{track['id']}", json=edit).status_code == 200
    (track,) = tracks(client)
    assert track["title"] == "Tagged"
    assert track["uniqueId"] is None


def test_rowid_routes_do_not_reach_other_episodes(client):
    other_episode = f"/api/episodes/{EPISODE + 1}/tracks"
    add(client, other_episode, uniqueId="theirs", title="Theirs")
    (theirs,) = tracks(client, other_episode)

    wrong_url = f"{TRACKS}/{theirs['id']}"
    client.put(wrong_url, json={**theirs, "title": "Hijacked"})
    client.delete(wrong_url)
    assert tracks(client, other_episode) == [theirs]
