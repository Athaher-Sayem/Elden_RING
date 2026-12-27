"""The maths of a battle. No database and no web code in here.

Two fighters each pick one of three strategies without knowing the other's
choice. One wins and one loses, so this is a zero-sum game, and it always has a
best mix of strategies for each side (a Nash equilibrium).
"""

import math
import random
from itertools import combinations

STRATEGIES = ("aggressive", "defensive", "balanced")

# Each strategy beats one other, like rock, paper, scissors. How much it helps
# depends on the stat it uses, so the best mix is different for every fighter.
BEATS = {"aggressive": "defensive", "defensive": "balanced", "balanced": "aggressive"}
USES = {"aggressive": "physical_power", "defensive": "defense", "balanced": "speed"}
STATS = ("magic_power", "physical_power", "defense", "speed")

POWER_WEIGHT = 3.0
STRATEGY_WEIGHT = 1.5
EPSILON = 1e-9


def win_chance(first, second, first_strategy, second_strategy):
    """The chance, from 0 to 1, that `first` wins one round."""
    power = [max(1, sum(getattr(f, stat) for stat in STATS)) for f in (first, second)]
    score = POWER_WEIGHT * math.log(power[0] / power[1])
    if BEATS[first_strategy] == second_strategy:
        score += STRATEGY_WEIGHT * getattr(first, USES[first_strategy]) / 100
    if BEATS[second_strategy] == first_strategy:
        score -= STRATEGY_WEIGHT * getattr(second, USES[second_strategy]) / 100
    return 1 / (1 + math.exp(-score))


def payoff_matrix(first, second):
    """Rows are the strategies of `first`, columns those of `second`."""
    return [[win_chance(first, second, a, b) for b in STRATEGIES] for a in STRATEGIES]


def _solve_linear(rows):
    """Gaussian elimination on rows of [coefficients..., result]. None if there is no single answer."""
    rows = [row[:] for row in rows]
    size = len(rows)
    for column in range(size):
        pivot = max(range(column, size), key=lambda r: abs(rows[r][column]))
        if abs(rows[pivot][column]) < 1e-12:
            return None
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for r in range(size):
            if r != column:
                factor = rows[r][column] / rows[column][column]
                rows[r] = [x - factor * y for x, y in zip(rows[r], rows[column])]
    return [rows[i][size] / rows[i][i] for i in range(size)]


def _equalising_mix(matrix, own, other):
    """The mix over `own` rows that makes every column in `other` pay the same."""
    equations = [[matrix[r][c] for r in own] + [-1.0, 0.0] for c in other]
    equations.append([1.0] * len(own) + [0.0, 1.0])
    solution = _solve_linear(equations)
    if solution is None or min(solution[:-1]) < -EPSILON:
        return None
    mix = [0.0] * len(matrix)
    for r, share in zip(own, solution):
        mix[r] = max(0.0, share)
    return mix


def solve(matrix):
    """Best mix for each side and the value of the game: (rows, columns, value).

    Tries every set of strategies the two sides could be mixing. A pair is the
    answer when neither side can do better by switching.
    """
    size = len(matrix)
    turned = [list(column) for column in zip(*matrix)]
    for count in range(1, size + 1):
        for own in combinations(range(size), count):
            for other in combinations(range(size), count):
                x = _equalising_mix(matrix, own, other)
                y = _equalising_mix(turned, other, own)
                if x is None or y is None:
                    continue
                guaranteed = min(sum(x[r] * matrix[r][c] for r in range(size)) for c in range(size))
                allowed = max(sum(y[c] * matrix[r][c] for c in range(size)) for r in range(size))
                if allowed - guaranteed < 1e-7:
                    return x, y, (guaranteed + allowed) / 2
    raise ArithmeticError("No equilibrium found")


def mix_for(strategy, best):
    """A named strategy as a mix, or the best mix when the name is "best"."""
    return best if strategy == "best" else [float(name == strategy) for name in STRATEGIES]


def fight(first, second, first_strategy, second_strategy, rounds=1, rng=random):
    """Play `rounds` rounds. Returns the chance per round and how many `first` won."""
    matrix = payoff_matrix(first, second)
    best_first, best_second, _ = solve(matrix)
    x, y = mix_for(first_strategy, best_first), mix_for(second_strategy, best_second)
    chance = sum(x[r] * y[c] * matrix[r][c] for r in range(3) for c in range(3))
    wins = sum(rng.random() < chance for _ in range(rounds))
    return chance, wins
