"""Integration tests for Flask backend APIs, Auth, Ratings, Watchlist, and Recommendations."""

from __future__ import annotations

import pytest

from backend.app import create_app
from backend.config import TestConfig
from backend.extensions import db
from backend.models.movie import Movie, MovieSimilarity
from backend.models.recommendation import ModelRun


@pytest.fixture()
def client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        movies = [
            Movie(
                id=1,
                title="Inception (2010)",
                clean_title="Inception",
                release_year=2010,
                genres="Action|Sci-Fi|Thriller",
                tmdb_id=27205,
                avg_rating=4.6,
                rating_count=1200,
                popularity_score=7.5,
                top_tags="dream|heist|mind-bending",
            ),
            Movie(
                id=2,
                title="Interstellar (2014)",
                clean_title="Interstellar",
                release_year=2014,
                genres="Adventure|Drama|Sci-Fi",
                tmdb_id=157336,
                avg_rating=4.5,
                rating_count=1100,
                popularity_score=7.4,
                top_tags="space|time-travel|emotional",
            ),
            Movie(
                id=3,
                title="Blade Runner 2049 (2017)",
                clean_title="Blade Runner 2049",
                release_year=2017,
                genres="Sci-Fi|Drama",
                tmdb_id=335984,
                avg_rating=4.3,
                rating_count=800,
                popularity_score=6.8,
                top_tags="cyberpunk|visually-stunning",
            ),
            Movie(
                id=4,
                title="The Notebook (2004)",
                clean_title="The Notebook",
                release_year=2004,
                genres="Drama|Romance",
                tmdb_id=11036,
                avg_rating=3.8,
                rating_count=600,
                popularity_score=6.0,
                top_tags="romance|tearjerker",
            ),
        ]
        db.session.add_all(movies)
        db.session.add_all(
            [
                MovieSimilarity(movie_id=1, neighbor_id=2, similarity=0.88, co_rating_count=320),
                MovieSimilarity(movie_id=2, neighbor_id=1, similarity=0.88, co_rating_count=320),
                MovieSimilarity(movie_id=1, neighbor_id=3, similarity=0.74, co_rating_count=210),
                MovieSimilarity(movie_id=3, neighbor_id=1, similarity=0.74, co_rating_count=210),
            ]
        )
        db.session.add(
            ModelRun(
                execution_mode="local_mapreduce",
                ratings_processed=5000,
                movies_indexed=3,
                similarity_edges=4,
                elapsed_seconds=0.4,
            )
        )
        db.session.commit()

    with app.test_client() as test_client:
        yield test_client


def _register_and_login(client, username="alice", email="alice@example.com"):
    reg = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "secret123"},
    )
    assert reg.status_code == 201
    data = reg.get_json()
    return data["access_token"], data["user"]


def test_auth_register_login_me_and_logout(client):
    token, user = _register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["username"] == "alice"

    # Duplicate registration fails cleanly
    dup = client.post(
        "/api/auth/register",
        json={"username": "alice", "email": "other@example.com", "password": "secret123"},
    )
    assert dup.status_code == 409

    # Logout revokes token
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401

    # Login issues new valid token
    login_res = client.post(
        "/api/auth/login",
        json={"identifier": "alice@example.com", "password": "secret123"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["user"]["id"] == user["id"]


def test_movies_search_and_detail(client):
    res = client.get("/api/movies/search?q=Inception")
    assert res.status_code == 200
    movies = res.get_json()["movies"]
    assert len(movies) == 1
    assert movies[0]["clean_title"] == "Inception"

    genre_res = client.get("/api/movies?genre=Romance")
    assert genre_res.status_code == 200
    assert [m["id"] for m in genre_res.get_json()["movies"]] == [4]

    detail_res = client.get("/api/movies/1")
    assert detail_res.status_code == 200
    detail = detail_res.get_json()["movie"]
    assert detail["tmdb_id"] == 27205
    assert "Inception" in detail["overview"]


def test_rating_upsert_prevents_duplicates_and_updates_recommendations(client):
    token, user = _register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    # Submit rating 5.0 for Inception (1) and 2.0 for The Notebook (4)
    r1 = client.post("/api/ratings", json={"movie_id": 1, "rating": 5.0}, headers=headers)
    assert r1.status_code == 201
    r2 = client.post("/api/ratings", json={"movie_id": 4, "rating": 2.0}, headers=headers)
    assert r2.status_code == 201

    # Updating rating on Inception updates existing row rather than duplicating
    r1_upd = client.post("/api/ratings", json={"movie_id": 1, "rating": 4.5}, headers=headers)
    assert r1_upd.status_code == 200

    hist = client.get("/api/ratings/history", headers=headers)
    assert hist.status_code == 200
    assert hist.get_json()["total"] == 2

    # Recommendations exclude already rated (1, 4) and recommend Interstellar (2) via CF
    rec_res = client.get(f"/api/recommendations/{user['id']}", headers=headers)
    assert rec_res.status_code == 200
    recs = rec_res.get_json()["recommendations"]
    rec_ids = [r["movie_id"] for r in recs]
    assert 1 not in rec_ids
    assert 4 not in rec_ids
    assert 2 in rec_ids
    assert recs[0]["movie_id"] == 2
    assert "Inception" in recs[0]["reason"]


def test_user_cannot_access_other_users_recommendations(client):
    token_a, user_a = _register_and_login(client, "alice", "alice@example.com")
    _token_b, user_b = _register_and_login(client, "bob", "bob@example.com")

    forbidden = client.get(
        f"/api/recommendations/{user_b['id']}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert forbidden.status_code == 403


def test_watchlist_crud_and_analytics_endpoints(client):
    token, _ = _register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    add_res = client.post("/api/watchlist", json={"movie_id": 2}, headers=headers)
    assert add_res.status_code == 201

    patch_res = client.patch("/api/watchlist/2", json={"watched": True}, headers=headers)
    assert patch_res.status_code == 200
    assert patch_res.get_json()["item"]["watched"] is True

    wl_res = client.get("/api/watchlist", headers=headers)
    assert wl_res.status_code == 200
    assert wl_res.get_json()["stats"] == {"total": 1, "watched": 1, "unwatched": 0}

    client.post("/api/ratings", json={"movie_id": 1, "rating": 5.0}, headers=headers)

    ov = client.get("/api/analytics/overview", headers=headers)
    assert ov.status_code == 200
    assert ov.get_json()["user_stats"]["total_rated"] == 1
    assert ov.get_json()["engine_stats"]["similarity_edges"] == 4

    genres = client.get("/api/analytics/genres", headers=headers)
    assert genres.status_code == 200
    assert len(genres.get_json()["user_genres"]) >= 1

    ratings_an = client.get("/api/analytics/ratings", headers=headers)
    assert ratings_an.status_code == 200
    assert len(ratings_an.get_json()["trends"]) == 1

    del_res = client.delete("/api/watchlist/2", headers=headers)
    assert del_res.status_code == 200
    wl_after = client.get("/api/watchlist", headers=headers)
    assert wl_after.get_json()["stats"]["total"] == 0
