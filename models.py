from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def timestamp(value):
    return value.isoformat() + "Z"  # saved in UTC


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        # No email here: everybody can read this list.
        return {"id": self.id, "username": self.username, "created_at": timestamp(self.created_at)}


class Character(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True, index=True)
    title = db.Column(db.String(100), nullable=False)
    magic_power = db.Column(db.Integer, default=50)
    physical_power = db.Column(db.Integer, default=50)
    weapon = db.Column(db.String(100))
    defense = db.Column(db.Integer, default=50)
    speed = db.Column(db.Integer, default=50)
    image = db.Column(db.String(500))
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=now)

    reviews = db.relationship("Review", backref="character", cascade="all, delete-orphan")
    ratings = db.relationship("Rating", backref="character", cascade="all, delete-orphan")
    battles_as_char1 = db.relationship(
        "Battle", foreign_keys="Battle.character1_id", backref="char1", cascade="all, delete-orphan"
    )
    battles_as_char2 = db.relationship(
        "Battle", foreign_keys="Battle.character2_id", backref="char2", cascade="all, delete-orphan"
    )

    @property
    def overall_score(self):
        return (self.magic_power + self.physical_power + self.defense + self.speed) / 4


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    character_id = db.Column(db.Integer, db.ForeignKey("character.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=now, index=True)
    updated_at = db.Column(db.DateTime, default=now, onupdate=now)

    author = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "character_id": self.character_id,
            "character_name": self.character.name,
            "user_id": self.user_id,
            "username": self.author.username,
            "title": self.title,
            "content": self.content,
            "rating": self.rating,
            "created_at": timestamp(self.created_at),
        }


class Rating(db.Model):
    """One rating for each user and character. A review sets it too."""

    __table_args__ = (db.UniqueConstraint("character_id", "user_id", name="unique_user_character_rating"),)

    id = db.Column(db.Integer, primary_key=True)
    character_id = db.Column(db.Integer, db.ForeignKey("character.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"id": self.id, "character_id": self.character_id, "user_id": self.user_id, "rating": self.rating}


class Battle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    character1_id = db.Column(db.Integer, db.ForeignKey("character.id"), nullable=False, index=True)
    character2_id = db.Column(db.Integer, db.ForeignKey("character.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    winner_id = db.Column(db.Integer, db.ForeignKey("character.id"))
    char1_strategy = db.Column(db.String(100))
    char2_strategy = db.Column(db.String(100))
    char1_win_probability = db.Column(db.Float)
    char2_win_probability = db.Column(db.Float)
    simulation_rounds = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=now, index=True)

    def to_dict(self):
        winner = self.char1 if self.winner_id == self.character1_id else self.char2
        return {
            "id": self.id,
            "character1_id": self.character1_id,
            "character2_id": self.character2_id,
            "char1_name": self.char1.name,
            "char2_name": self.char2.name,
            "winner_id": self.winner_id,
            "winner_name": winner.name,
            "char1_strategy": self.char1_strategy,
            "char2_strategy": self.char2_strategy,
            "char1_win_probability": round(self.char1_win_probability * 100, 1),
            "char2_win_probability": round(self.char2_win_probability * 100, 1),
            "simulation_rounds": self.simulation_rounds,
            "created_at": timestamp(self.created_at),
        }
