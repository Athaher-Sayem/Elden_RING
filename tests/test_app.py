import pytest

from app import create_app
from models import User, db


@pytest.fixture
def app(tmp_path):
    app = create_app(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    yield app
    with app.app_context():
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


def named(client, name):
    return next(c for c in client.get("/api/characters").json if c["name"] == name)


def battle(client, **changes):
    data = {"character1_id": named(client, "Ranni")["id"], "character2_id": named(client, "Malenia")["id"], "rounds": 1}
    return client.post("/api/simulate-battle", json={**data, **changes})


@pytest.mark.parametrize("path", ["/", "/character/1", "/reviews", "/game-theory", "/analytics", "/add-character"])
def test_pages_open(client, path):
    assert client.get(path).status_code == 200


def test_unknown_things_are_404(client):
    assert client.get("/character/999").status_code == 404
    assert client.get("/api/characters/999").json == {"error": "Character not found."}
    assert client.delete("/api/reviews/999").status_code == 404


def test_a_battle_is_fought_and_saved(client):
    before = client.get("/api/battles").json["total"]
    result = battle(client, rounds=101, char1_strategy="best", char2_strategy="aggressive")
    assert result.status_code == 201
    assert result.json["char1_wins"] + result.json["char2_wins"] == 101
    history = client.get("/api/battles").json
    assert history["total"] == before + 1
    assert history["battles"][0]["winner_name"] in ("Ranni", "Malenia")


@pytest.mark.parametrize("changes", [
    {"rounds": 0}, {"rounds": 2}, {"rounds": 100001}, {"rounds": "many"}, {"rounds": 1.5}, {"char1_strategy": "cheat"},
    {"char1_strategy": ["best"]}, {"character1_id": 999}, {"character1_id": None}, {"character2_id": 1, "character1_id": 1},
])
def test_wrong_battles_are_refused(client, changes):
    assert battle(client, **changes).status_code == 400


def test_matchup_shows_the_best_mix(client):
    data = client.get("/api/matchup?character1_id=1&character2_id=2").json
    assert len(data["matrix"]) == 3
    assert sum(data["char1_mix"]) == pytest.approx(1)
    assert 0 < data["char1_chance"] < 1


@pytest.mark.parametrize("metric", ["rating", "reviews", "battles", "power"])
def test_rankings(client, metric):
    assert len(client.get(f"/api/analytics/top-characters?metric={metric}&limit=5").json) == 5


def test_wins_and_battles_are_counted_on_both_sides(client):
    everyone = client.get("/api/characters").json
    assert sum(c["total_battles"] for c in everyone) == 10  # five demo battles with two fighters
    assert sum(c["total_wins"] for c in everyone) == 5


def test_a_review_changes_the_rating_and_deleting_it_changes_it_back(client):
    astel = named(client, "Astel")["id"]
    review = {"character_id": astel, "user_id": 1, "title": "Strange", "content": "Good", "rating": 2}
    first = client.post("/api/reviews", json=review).json["id"]
    second = client.post("/api/reviews", json={**review, "rating": 5}).json["id"]
    assert named(client, "Astel")["avg_rating"] == 5
    client.delete(f"/api/reviews/{second}")
    assert named(client, "Astel")["avg_rating"] == 2
    client.delete(f"/api/reviews/{first}")
    assert named(client, "Astel")["rating_count"] == 0


def test_reviews_are_about_the_right_character(client):
    assert all(r["character_name"] in r["content"] for r in client.get("/api/reviews").json)


def test_create_edit_and_delete_a_character(client):
    made = client.post("/api/characters", json={"name": "Tester", "title": "New", "speed": 70})
    assert made.status_code == 201 and made.json["magic_power"] == 50
    url = f"/api/characters/{made.json['id']}"
    changed = client.post(url, json={"title": "Newer"}).json
    assert (changed["title"], changed["speed"]) == ("Newer", 70)
    assert client.post(url, json={"name": "Ranni"}).status_code == 400
    assert client.post("/api/characters", json={"name": "X", "title": "Y", "speed": 101}).status_code == 400
    assert client.post("/api/characters", json={"name": " ", "title": "Y"}).status_code == 400
    assert client.post("/api/characters", json=["a"]).status_code == 400
    assert client.delete(url).status_code == 204


def test_a_character_with_reviews_and_battles_can_be_deleted_for_good(client, app):
    ranni = named(client, "Ranni")["id"]
    assert client.delete(f"/api/characters/{ranni}").status_code == 204
    assert client.get("/api/battles").json["total"] == 3
    again = create_app(app.config["SQLALCHEMY_DATABASE_URI"]).test_client()
    assert "Ranni" not in [c["name"] for c in again.get("/api/characters").json]


def test_search(client):
    names = lambda query: [c["name"] for c in client.get("/api/characters?" + query).json]
    assert names("q=RANNI") == ["Ranni"]
    assert names("q=%25") == []  # a percent sign is a letter, not a wildcard
    assert names("min_rating=5") == ["Malenia", "Marika"]
    assert names("sort=overall")[0] == "Marika"


def test_emails_are_not_public(client, app):
    with app.app_context():
        email = db.session.get(User, 1).email
    assert email not in client.get("/api/users").text
