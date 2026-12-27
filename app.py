import os

from flask import Flask, jsonify, render_template, request
from sqlalchemy import case, desc, func, or_
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest, HTTPException

import battle
from models import Battle, Character, Rating, Review, User, db
from seed import seed

STAT_FIELDS = ("magic_power", "physical_power", "defense", "speed")
TEXT_FIELDS = {"name": 100, "title": 100, "weapon": 100, "image": 500, "description": 2000}
MAX_ROUNDS = 1000


# ---------- Reading input ----------

def body():
    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Send a JSON object.")
    return data


def whole_number(data, key, low, high, default=None):
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise BadRequest(f"{key} must be a whole number.")
    try:
        value = int(value)
    except ValueError:
        raise BadRequest(f"{key} must be a whole number.") from None
    if not low <= value <= high:
        raise BadRequest(f"{key} must be from {low} to {high}.")
    return value


def text(data, key, limit, required=True):
    value = data.get(key) or ""
    if not isinstance(value, str):
        raise BadRequest(f"{key} must be text.")
    value = value.strip()
    if required and not value:
        raise BadRequest(f"{key} is missing.")
    if len(value) > limit:
        raise BadRequest(f"{key} can have at most {limit} characters.")
    return value


def limit_arg(name, default, high=100):
    return max(1, min(request.args.get(name, default, type=int), high))


def find(model, item_id):
    return db.get_or_404(model, item_id, description=f"{model.__name__} not found.")


def referenced(model, data, key):
    item = db.session.get(model, whole_number(data, key, 1, 2**31))
    if item is None:
        raise BadRequest(f"{key} does not exist.")
    return item


# ---------- Numbers about characters ----------

def summaries(characters):
    """Characters as dictionaries with their ratings, reviews and battles.

    One grouped query for each table, however many characters there are.
    """
    ids = [c.id for c in characters]
    ratings = {
        cid: (count, float(average))
        for cid, count, average in db.session.query(Rating.character_id, func.count(), func.avg(Rating.rating))
        .filter(Rating.character_id.in_(ids)).group_by(Rating.character_id)
    }
    reviews = dict(
        db.session.query(Review.character_id, func.count())
        .filter(Review.character_id.in_(ids)).group_by(Review.character_id).all()
    )
    battles, wins = {}, {}
    for column in (Battle.character1_id, Battle.character2_id):
        won = func.sum(case((Battle.winner_id == column, 1), else_=0))
        for cid, count, won_count in db.session.query(column, func.count(), won).filter(column.in_(ids)).group_by(column):
            battles[cid] = battles.get(cid, 0) + count
            wins[cid] = wins.get(cid, 0) + won_count
    result = []
    for c in characters:
        rating_count, average = ratings.get(c.id, (0, 0))
        fought = battles.get(c.id, 0)
        result.append({
            "id": c.id, "name": c.name, "title": c.title, "weapon": c.weapon or "", "image": c.image or "",
            "description": c.description or "", **{stat: getattr(c, stat) for stat in STAT_FIELDS},
            "overall_score": c.overall_score, "avg_rating": round(average, 2), "rating_count": rating_count,
            "review_count": reviews.get(c.id, 0), "total_battles": fought, "total_wins": wins.get(c.id, 0),
            "win_rate": round(wins.get(c.id, 0) / fought * 100, 1) if fought else 0,
        })
    return result


def set_rating(character_id, user_id, stars):
    rating = Rating.query.filter_by(character_id=character_id, user_id=user_id).first()
    if rating is None:
        rating = Rating(character_id=character_id, user_id=user_id)
        db.session.add(rating)
    rating.rating = stars
    return rating


def create_app(database=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database or os.environ.get("DATABASE_URL", "sqlite:///elden.db")
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    db.init_app(app)
    with app.app_context():
        db.create_all()
        seed()

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            return jsonify(error=error.description), error.code
        return error

    # ---------- Pages ----------

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/character/<int:char_id>")
    def character_page(char_id):
        find(Character, char_id)
        return render_template("character_detail.html")

    @app.get("/reviews")
    def reviews_page():
        return render_template("reviews.html")

    @app.get("/game-theory")
    def battle_page():
        return render_template("game_theory.html")

    @app.get("/analytics")
    def analytics_page():
        return render_template("analytics.html")

    @app.get("/add-character")
    def add_character_page():
        return render_template("add_character.html")

    # ---------- Characters ----------

    @app.get("/api/characters")
    @app.get("/api/analytics/search")
    def list_characters():
        args = request.args
        query = Character.query
        q = args.get("q", "").strip()
        if q:
            columns = (Character.name, Character.title, Character.weapon)
            query = query.filter(or_(*(column.icontains(q, autoescape=True) for column in columns)))
        query = query.filter(Character.magic_power.between(
            args.get("min_magic", 0, type=int), args.get("max_magic", 100, type=int)))
        total = Character.magic_power + Character.physical_power + Character.defense + Character.speed
        order = {"magic": desc(Character.magic_power), "physical": desc(Character.physical_power), "overall": desc(total)}
        found = query.order_by(order.get(args.get("sort"), Character.name), Character.name).all()
        lowest = args.get("min_rating", 0, type=float)
        return jsonify([c for c in summaries(found) if c["avg_rating"] >= lowest])

    @app.get("/api/characters/<int:char_id>")
    def get_character(char_id):
        return jsonify(summaries([find(Character, char_id)])[0])

    def save_character(character, data):
        for key, limit in TEXT_FIELDS.items():
            if key in data or character.id is None:
                setattr(character, key, text(data, key, limit, required=key in ("name", "title")))
        for key in STAT_FIELDS:
            if key in data or character.id is None:
                setattr(character, key, whole_number(data, key, 0, 100, default=50))
        db.session.add(character)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise BadRequest("A character with this name already exists.") from None
        return summaries([character])[0]

    @app.post("/api/characters")
    def create_character():
        return jsonify(save_character(Character(), body())), 201

    @app.post("/api/characters/<int:char_id>")
    def update_character(char_id):
        return jsonify(save_character(find(Character, char_id), body()))

    @app.delete("/api/characters/<int:char_id>")
    def delete_character(char_id):
        db.session.delete(find(Character, char_id))
        db.session.commit()
        return "", 204

    # ---------- Reviews and ratings ----------

    @app.get("/api/reviews")
    def list_reviews():
        query = Review.query
        character_id = request.args.get("character_id", type=int)
        if character_id is not None:
            query = query.filter_by(character_id=character_id)
        return jsonify([r.to_dict() for r in query.order_by(desc(Review.created_at), desc(Review.id))])

    @app.post("/api/reviews")
    def create_review():
        data = body()
        review = Review(
            character_id=referenced(Character, data, "character_id").id,
            user_id=referenced(User, data, "user_id").id,
            title=text(data, "title", 200),
            content=text(data, "content", 5000),
            rating=whole_number(data, "rating", 1, 5),
        )
        db.session.add(review)
        set_rating(review.character_id, review.user_id, review.rating)
        db.session.commit()
        return jsonify(review.to_dict()), 201

    @app.delete("/api/reviews/<int:review_id>")
    def delete_review(review_id):
        review = find(Review, review_id)
        pair = {"character_id": review.character_id, "user_id": review.user_id}
        db.session.delete(review)
        db.session.flush()
        # The rating follows the reviews that are left.
        latest = Review.query.filter_by(**pair).order_by(desc(Review.id)).first()
        if latest:
            set_rating(**pair, stars=latest.rating)
        else:
            Rating.query.filter_by(**pair).delete()
        db.session.commit()
        return "", 204

    @app.post("/api/ratings")
    def rate():
        data = body()
        rating = set_rating(
            referenced(Character, data, "character_id").id,
            referenced(User, data, "user_id").id,
            whole_number(data, "rating", 1, 5),
        )
        db.session.commit()
        return jsonify(rating.to_dict()), 201

    # ---------- Battles ----------

    def fighters(data):
        first, second = (referenced(Character, data, key) for key in ("character1_id", "character2_id"))
        if first is second:
            raise BadRequest("Choose two different characters.")
        return first, second

    @app.get("/api/matchup")
    def matchup():
        first, second = fighters(request.args)
        matrix = battle.payoff_matrix(first, second)
        best_first, best_second, value = battle.solve(matrix)
        return jsonify(
            strategies=battle.STRATEGIES, matrix=matrix, char1_name=first.name, char2_name=second.name,
            char1_mix=best_first, char2_mix=best_second, char1_chance=value,
        )

    @app.post("/api/simulate-battle")
    def simulate_battle():
        data = body()
        first, second = fighters(data)
        strategies = [data.get(key, "balanced") for key in ("char1_strategy", "char2_strategy")]
        if any(s != "best" and s not in battle.STRATEGIES for s in strategies):
            raise BadRequest("This strategy does not exist.")
        rounds = whole_number(data, "rounds", 1, MAX_ROUNDS, default=1)
        if rounds % 2 == 0:
            raise BadRequest("rounds must be an odd number, so that there is always a winner.")
        chance, wins = battle.fight(first, second, *strategies, rounds)
        winner = first if wins * 2 > rounds else second
        saved = Battle(
            character1_id=first.id, character2_id=second.id, winner_id=winner.id,
            char1_strategy=strategies[0], char2_strategy=strategies[1],
            char1_win_probability=chance, char2_win_probability=1 - chance, simulation_rounds=rounds,
        )
        db.session.add(saved)
        db.session.commit()
        return jsonify(**saved.to_dict(), char1_wins=wins, char2_wins=rounds - wins), 201

    @app.get("/api/battles")
    def list_battles():
        page = Battle.query.order_by(desc(Battle.created_at), desc(Battle.id)).paginate(
            page=max(1, request.args.get("page", 1, type=int)), per_page=limit_arg("per_page", 10), error_out=False)
        return jsonify(
            battles=[b.to_dict() for b in page.items], total=page.total, pages=page.pages, current_page=page.page)

    # ---------- Analytics ----------

    @app.get("/api/analytics/top-characters")
    def top_characters():
        rankings = {
            "rating": lambda c: (c["avg_rating"], c["rating_count"]),
            "reviews": lambda c: c["review_count"],
            "battles": lambda c: (c["total_wins"], c["win_rate"]),
            "power": lambda c: c["overall_score"],
        }
        metric = request.args.get("metric", "rating")
        if metric not in rankings:
            raise BadRequest("metric must be rating, reviews, battles or power.")
        everyone = summaries(Character.query.order_by(Character.name).all())
        return jsonify(sorted(everyone, key=rankings[metric], reverse=True)[:limit_arg("limit", 10)])

    @app.get("/api/analytics/character-comparison")
    def compare():
        ids = request.args.getlist("ids", type=int)[:50]
        if not ids:
            raise BadRequest("Choose at least one character.")
        return jsonify(summaries(Character.query.filter(Character.id.in_(ids)).order_by(Character.name).all()))

    @app.get("/api/analytics/database-stats")
    def database_stats():
        average = db.session.query(func.avg(Rating.rating)).scalar() or 0
        return jsonify(
            total_characters=Character.query.count(), total_users=User.query.count(),
            total_reviews=Review.query.count(), total_ratings=Rating.query.count(),
            total_battles=Battle.query.count(), avg_character_rating=round(float(average), 2),
        )

    @app.get("/api/users")
    def list_users():
        return jsonify([u.to_dict() for u in User.query.order_by(User.username)])

    return app


if __name__ == "__main__":
    create_app().run()
