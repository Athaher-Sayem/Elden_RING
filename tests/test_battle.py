import random
from types import SimpleNamespace

import pytest

import battle


def fighter(magic=50, physical=50, defense=50, speed=50):
    return SimpleNamespace(magic_power=magic, physical_power=physical, defense=defense, speed=speed)


def test_rock_paper_scissors_is_an_even_mix():
    x, y, value = battle.solve([[0, -1, 1], [1, 0, -1], [-1, 1, 0]])
    assert x == pytest.approx([1 / 3] * 3) and y == pytest.approx([1 / 3] * 3) and value == pytest.approx(0)


def test_known_two_by_two_game():
    # Textbook answer: x = (d - c) / (a + d - b - c) = 1/4, value = 1/2
    x, y, value = battle.solve([[2, 0], [0, 2 / 3]])
    assert x == pytest.approx([1 / 4, 3 / 4]) and value == pytest.approx(1 / 2)


def test_a_dominant_strategy_is_always_played():
    x, y, value = battle.solve([[0.9, 0.8, 0.7], [0.1, 0.2, 0.3], [0.5, 0.5, 0.5]])
    assert x == [1, 0, 0] and y == [0, 0, 1] and value == pytest.approx(0.7)


def test_nobody_can_beat_the_best_mix():
    rng = random.Random(7)
    for i in range(500):
        # Few different numbers give many ties, which are the difficult cases.
        matrix = [[rng.randint(0, 3) if i % 2 else rng.random() for _ in range(3)] for _ in range(3)]
        x, y, value = battle.solve(matrix)
        assert sum(x) == pytest.approx(1) and sum(y) == pytest.approx(1)
        assert all(sum(x[r] * matrix[r][c] for r in range(3)) >= value - 1e-6 for c in range(3))
        assert all(sum(y[c] * matrix[r][c] for c in range(3)) <= value + 1e-6 for r in range(3))


def test_chances_of_both_sides_add_up_to_one():
    a, b = fighter(90, 70, 60, 80), fighter(40, 95, 85, 30)
    for s in battle.STRATEGIES:
        for t in battle.STRATEGIES:
            assert battle.win_chance(a, b, s, t) + battle.win_chance(b, a, t, s) == pytest.approx(1)


def test_stats_and_strategy_both_matter():
    assert battle.win_chance(fighter(90), fighter(50), "balanced", "balanced") > 0.5
    assert battle.win_chance(fighter(), fighter(), "aggressive", "defensive") > 0.5
    assert battle.win_chance(fighter(), fighter(), "balanced", "defensive") < 0.5
    assert battle.solve(battle.payoff_matrix(fighter(), fighter()))[2] == pytest.approx(0.5)


def test_fighters_with_no_stats_do_not_crash():
    zero = fighter(0, 0, 0, 0)
    assert battle.fight(zero, zero, "best", "best")[0] == pytest.approx(0.5)


def test_many_rounds_come_close_to_the_chance():
    chance, wins = battle.fight(fighter(80), fighter(60), "best", "aggressive", 20001, random.Random(3))
    assert wins / 20001 == pytest.approx(chance, abs=0.02)
