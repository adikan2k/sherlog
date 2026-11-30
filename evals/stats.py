"""Intervals for the eval (DESIGN-WEEK2 7, decision D-039).

Model rows run three times per case. The runs of one case are averaged first, so the
unit the bootstrap resamples is the case (30 of them), not the run (90 that are not
independent). A paired comparison resamples the per-case differences between two rows.
A difference is claimed only when its interval leaves out zero.
"""

import random
from collections import defaultdict

N_RESAMPLES = 2000
SEED = 20261130


def bootstrap_ci(
    values: list[float], n: int = N_RESAMPLES, seed: int = SEED
) -> tuple[float, float, float]:
    """(mean, 2.5th percentile, 97.5th percentile) of the mean, resampling values."""
    if not values:
        return (float("nan"),) * 3
    values = [float(v) for v in values]
    rng = random.Random(seed)
    k = len(values)
    means = sorted(sum(rng.choices(values, k=k)) / k for _ in range(n))
    return sum(values) / k, means[int(0.025 * n)], means[min(n - 1, int(0.975 * n))]


def paired_ci(
    a: list[float], b: list[float], n: int = N_RESAMPLES, seed: int = SEED
) -> tuple[float, float, float]:
    """The mean of a - b, case by case, with its interval."""
    if len(a) != len(b):
        raise ValueError(f"paired lists differ in length: {len(a)} and {len(b)}")
    return bootstrap_ci([x - y for x, y in zip(a, b, strict=True)], n, seed)


def per_case_means(scores, attr: str) -> dict[str, float]:
    """Each case's mean over its runs of one score; runs where it is None are skipped."""
    by_case: dict[str, list[float]] = defaultdict(list)
    for s in scores:
        value = getattr(s, attr)
        if value is not None:
            by_case[s.case_id].append(float(value))
    return {case: sum(v) / len(v) for case, v in by_case.items() if v}
