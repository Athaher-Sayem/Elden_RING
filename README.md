# Lands Between Arena

Compare 20 characters from Elden Ring, let two of them fight, and see what game theory says each one should do. Built with Flask, SQLAlchemy and plain JavaScript.

[![CI](https://github.com/Athaher-Sayem/Elden_RING/actions/workflows/ci.yml/badge.svg)](https://github.com/Athaher-Sayem/Elden_RING/actions/workflows/ci.yml)

![The battle arena: a table with the chance to win for every pair of strategies, and the best mix for both fighters](docs/arena.png)

## How it fits together

```mermaid
flowchart TD
    U[Browser] --> F[app.py: Flask]
    F --> D[(SQLite)]
    F --> C[Two fighters]
    C --> G[battle.py: 3 x 3 table of chances]
    G --> N[Best mix of strategies: Nash equilibrium]
    N --> W[Battle and winner]
    W --> D
    F --> R[Reviews and ratings]
    R --> D
    D --> A[Analytics]
```

## Run it

Needs Python 3.10 or newer.

```bash
python -m venv .venv
.venv/Scripts/activate        # Linux and macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. The first start creates a SQLite database with demo data. Run the tests with `pip install pytest` and `pytest`.

There is no login: everybody who can open the app can change and delete data. Keep it on your own computer.

## The game theory

Both fighters pick a strategy without knowing the other's choice:

- Aggressive beats defensive, and works better with high physical power.
- Defensive beats balanced, and works better with high defense.
- Balanced beats aggressive, and works better with high speed.

This gives a 3 × 3 table of chances. One side's gain is the other side's loss, so it is a zero-sum game, and there is always a mix of strategies that nobody can beat (a Nash equilibrium). `battle.py` finds it exactly by trying every set of strategies the two sides could mix, and solving the linear equations for each.

A test creates 500 random games and checks that no strategy does better against the answer.

The stats and the rules are invented for this project. They are not from the game.

## The database

| Table | Holds |
|---|---|
| `character` | Name, title, weapon and four stats |
| `user` | Who writes reviews |
| `review`, `rating` | A review also sets that user's rating. There is one rating for each user and character |
| `battle` | Both fighters, their strategies, the chance and the winner |

The character list needs ratings, reviews and wins for every row. `summaries()` in `app.py` gets them with one grouped query per table, instead of new queries for each character.

---

A student project. Elden Ring belongs to FromSoftware and Bandai Namco, who have no connection to it.

## Licence

[MIT](LICENSE).
