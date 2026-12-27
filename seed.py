"""Demo data for the first start."""

import json
import random
from pathlib import Path

import battle
from models import Battle, Character, Rating, Review, User, db

REVIEWS = [
    ("Marika", "Incredible Power", "Marika's command over reality is unmatched. A true demigod.", 5),
    ("Malenia", "Deadly Efficiency", "Malenia's combat skills are unparalleled. Every move is lethal.", 5),
    ("Radahn", "Gravity Master", "Radahn's control over gravity makes him a force to be reckoned with.", 4),
    ("Mohg", "Chaotic Magic", "Mohg's blood magic is devastatingly effective in battle.", 4),
    ("Blaidd", "Loyal Fighter", "Blaidd fights with honor and strength. A true warrior.", 4),
    ("Ranni", "Mysterious", "Ranni's motives are unclear, but her power is evident.", 3),
    ("Fia", "Underestimated", "Don't let Fia's appearance fool you. She's dangerous.", 3),
]
MATCHES = [("Ranni", "Malenia"), ("Radahn", "Mohg"), ("Blaidd", "Rykard"), ("Ranni", "Radahn"), ("Malenia", "Marika")]


def seed():
    """Fill an empty database. Deleted characters must not come back on the next start."""
    if db.session.query(User.id).first() or db.session.query(Character.id).first():
        return
    data = json.loads(Path(__file__).with_name("characters.json").read_text(encoding="utf-8"))
    people = {item["name"]: Character(**item) for item in data}
    users = [User(username=name, email=f"{name}@example.com") for name in ("player1", "player2", "analyst")]
    db.session.add_all([*people.values(), *users])
    db.session.flush()

    for i, (name, title, content, stars) in enumerate(REVIEWS):
        ids = {"character_id": people[name].id, "user_id": users[i % len(users)].id}
        db.session.add_all([Review(title=title, content=content, rating=stars, **ids), Rating(rating=stars, **ids)])

    rng = random.Random(1)
    for a, b in MATCHES:
        first, second = people[a], people[b]
        chance, wins = battle.fight(first, second, "best", "best", 1, rng)
        db.session.add(
            Battle(
                character1_id=first.id, character2_id=second.id, winner_id=first.id if wins else second.id,
                char1_strategy="best", char2_strategy="best",
                char1_win_probability=chance, char2_win_probability=1 - chance,
            )
        )
    db.session.commit()
