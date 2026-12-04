"""Fitting and scoring the confidence number (D-092), in plain Python.

- fit_logistic: L2-penalised logistic regression by Newton's method; the intercept is
  not penalised. A few hundred runs and seven weights need nothing more.
- brier, calibration_error, reliability: how close stated chances come to outcomes.
- grouped_folds, choose_l2: cross-validation that keeps a case's runs in one fold, so a
  case never helps predict itself.
- accuracy_at: how often the most confident answers are right, at a given coverage.
"""

from __future__ import annotations

import math
import random

from evals.stats import SEED

L2_GRID = (0.1, 1.0, 10.0)


def right(s) -> bool:
    """A run's main claim is right: the kind of cause and the top segment (or object)."""
    return bool(s.cause_type_ok and s.where_top1)


def predict(w: list[float], x: list[float]) -> float:
    z = w[0] + sum(wi * xi for wi, xi in zip(w[1:], x, strict=True))
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting; `a` is positive definite here."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            for c in range(col, n + 1):
                m[r][c] -= f * m[col][c]
    out = [0.0] * n
    for r in range(n - 1, -1, -1):
        out[r] = (m[r][n] - sum(m[r][c] * out[c] for c in range(r + 1, n))) / m[r][r]
    return out


def fit_logistic(X: list[list[float]], y: list[int], l2: float, iters: int = 50) -> list[float]:
    """Weights [intercept, w1, ...] minimising log loss + l2/2 * |w|^2 (intercept free)."""
    k = len(X[0]) + 1
    w = [0.0] * k
    rows = [[1.0, *x] for x in X]
    for _ in range(iters):
        grad = [l2 * w[j] if j else 0.0 for j in range(k)]
        hess = [[(l2 if i == j and i else 0.0) for j in range(k)] for i in range(k)]
        for r, t in zip(rows, y, strict=True):
            p = predict(w, r[1:])
            for i in range(k):
                grad[i] += (p - t) * r[i]
                for j in range(k):
                    hess[i][j] += p * (1 - p) * r[i] * r[j]
        hess[0][0] += 1e-9  # an all-right or all-wrong fold leaves the intercept flat
        step = _solve(hess, grad)
        w = [wi - si for wi, si in zip(w, step, strict=True)]
        if max(abs(s) for s in step) < 1e-10:
            break
    return w


def brier(ps: list[float], ys: list[int]) -> float:
    return sum((p - y) ** 2 for p, y in zip(ps, ys, strict=True)) / len(ps)


def _bins(ps: list[float], ys: list[int], bins: int) -> list[list[tuple[float, int]]]:
    pairs = sorted(zip(ps, ys, strict=True), key=lambda t: t[0])
    size = len(pairs) // bins
    cuts = [i * size for i in range(bins)] + [len(pairs)]
    return [pairs[cuts[i] : cuts[i + 1]] for i in range(bins) if cuts[i + 1] > cuts[i]]


def reliability(ps: list[float], ys: list[int], bins: int = 5) -> list[tuple[float, float, int]]:
    """(mean p, share right, runs) per bin of equal count, the last taking the remainder."""
    return [
        (sum(p for p, _ in b) / len(b), sum(y for _, y in b) / len(b), len(b))
        for b in _bins(ps, ys, bins)
    ]


def calibration_error(ps: list[float], ys: list[int], bins: int = 5) -> float:
    """The size-weighted mean of |mean p - share right| over bins of equal count."""
    table = reliability(ps, ys, bins)
    n = sum(size for *_, size in table)
    return sum(size * abs(mp - hit) for mp, hit, size in table) / n


def grouped_folds(case_ids: list[str], k: int = 5, seed: int = SEED) -> list[int]:
    """A fold per run; every run of a case gets its case's fold."""
    cases = sorted(set(case_ids))
    random.Random(seed).shuffle(cases)
    fold = {c: i % k for i, c in enumerate(cases)}
    return [fold[c] for c in case_ids]


def _oof(X, y, folds, l2) -> list[float]:
    out = [0.0] * len(y)
    for f in sorted(set(folds)):
        train = [i for i, g in enumerate(folds) if g != f]
        w = fit_logistic([X[i] for i in train], [y[i] for i in train], l2)
        for i, g in enumerate(folds):
            if g == f:
                out[i] = predict(w, X[i])
    return out


def choose_l2(
    X: list[list[float]], y: list[int], case_ids: list[str], grid=L2_GRID, k: int = 5
) -> tuple[float, list[float]]:
    """The penalty with the lowest out-of-fold Brier score (ties: the larger), and its
    out-of-fold p per run."""
    folds = grouped_folds(case_ids, k)
    best = None
    for l2 in sorted(grid, reverse=True):
        oof = _oof(X, y, folds, l2)
        b = brier(oof, y)
        if best is None or b < best[0] - 1e-12:
            best = (b, l2, oof)
    return best[1], best[2]


def accuracy_at(ps: list[float | None], ys: list[int], coverage: float) -> float | None:
    """Share right among the round(coverage * runs) runs with the highest p. A None p
    (an abstention) is never covered; too few answered runs gives None."""
    n = round(coverage * len(ps))
    answered = sorted(
        ((p, y) for p, y in zip(ps, ys, strict=True) if p is not None), key=lambda t: -t[0]
    )
    if n == 0 or len(answered) < n:
        return None
    return sum(y for _, y in answered[:n]) / n
