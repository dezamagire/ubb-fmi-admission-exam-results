"""Statistics over exam results."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Optional, Sequence

import numpy as np

from .models import Candidate, ExamResults, Status

DEFAULT_PASS_MARK = 5.0


@dataclass
class Summary:
    """Descriptive statistics for a set of grades."""

    count: int
    mean: float
    median: float
    std: float
    min: float
    max: float
    q1: float
    q3: float
    p10: float
    p90: float
    skewness: float
    modes: list[float]
    mode_count: int
    passed: int
    pass_mark: float
    perfect: int

    @property
    def iqr(self) -> float:
        return self.q3 - self.q1

    @property
    def pass_rate(self) -> float:
        return self.passed / self.count if self.count else 0.0

    def as_dict(self) -> dict:
        d = asdict(self)
        d["iqr"] = self.iqr
        d["pass_rate"] = self.pass_rate
        return d


@dataclass
class Attendance:
    registered: int
    graded: int
    absent: int
    annulled: int
    other: int

    @property
    def turnout(self) -> float:
        return (self.registered - self.absent) / self.registered if self.registered else 0.0

    def as_dict(self) -> dict:
        d = asdict(self)
        d["turnout"] = self.turnout
        return d


@dataclass
class Standing:
    """Where one candidate sits relative to everyone else."""

    candidate: Candidate
    rank: Optional[int] = None
    out_of: int = 0
    tied_with: int = 0
    percentile: Optional[float] = None
    """Share of graded candidates with a strictly lower grade (0–100)."""
    discipline_rank: Optional[int] = None
    discipline_out_of: int = 0
    discipline_percentile: Optional[float] = None
    z_score: Optional[float] = None
    passed: Optional[bool] = None
    neighbours: list[Candidate] = field(default_factory=list)

    @property
    def top_percent(self) -> Optional[float]:
        if self.rank is None or not self.out_of:
            return None
        return 100.0 * self.rank / self.out_of


def summarize(grades: Sequence[float], pass_mark: float = DEFAULT_PASS_MARK) -> Optional[Summary]:
    """Describe ``grades``. Returns ``None`` for an empty sequence."""
    if len(grades) == 0:
        return None
    arr = np.asarray(grades, dtype=float)
    std = float(arr.std())
    skew = float(((arr - arr.mean()) ** 3).mean() / std**3) if std > 0 else 0.0
    # Grades have two decimals; key on hundredths so 8.1 and 8.10 count together.
    counts = Counter(int(round(g * 100)) for g in arr)
    top = max(counts.values())
    modes = sorted(k / 100 for k, v in counts.items() if v == top)
    q1, med, q3, p10, p90 = np.percentile(arr, [25, 50, 75, 10, 90])
    return Summary(
        count=int(arr.size),
        mean=float(arr.mean()),
        median=float(med),
        std=std,
        min=float(arr.min()),
        max=float(arr.max()),
        q1=float(q1),
        q3=float(q3),
        p10=float(p10),
        p90=float(p90),
        skewness=skew,
        modes=modes,
        mode_count=top,
        passed=int((arr >= pass_mark).sum()),
        pass_mark=pass_mark,
        perfect=int((arr >= 10).sum()),
    )


def summarize_results(
    results: ExamResults, pass_mark: float = DEFAULT_PASS_MARK
) -> dict[str, Optional[Summary]]:
    """Summary for everyone (key ``"All"``) and for each discipline."""
    out: dict[str, Optional[Summary]] = {"All": summarize(results.grades, pass_mark)}
    for d in results.disciplines:
        out[d] = summarize(results.filter(d).grades, pass_mark)
    return out


def attendance(results: ExamResults) -> Attendance:
    c = Counter(cand.status for cand in results)
    return Attendance(
        registered=len(results),
        graded=c[Status.GRADED],
        absent=c[Status.ABSENT],
        annulled=c[Status.ANNULLED],
        other=c[Status.OTHER],
    )


BAND_EDGES = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def grade_bands(grades: Sequence[float]) -> list[tuple[str, int]]:
    """Count grades in whole-point bands: ``1.00–1.99``, …, ``9.00–9.99``, ``10``."""
    arr = np.asarray(grades, dtype=float)
    bands: list[tuple[str, int]] = []
    for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
        n = int(((arr >= lo) & (arr < hi)).sum())
        bands.append((f"{lo}.00–{lo}.99", n))
    bands.append(("10.00", int((arr >= 10).sum())))
    # Drop leading empty bands (nobody scores below the starting point, usually 1.00).
    while bands and bands[0][1] == 0:
        bands.pop(0)
    return bands


def _rank(grade: float, pool: np.ndarray) -> tuple[int, float, int]:
    """Competition rank ("1224"), percentile below, and number of ties."""
    higher = int((pool > grade + 1e-9).sum())
    lower = int((pool < grade - 1e-9).sum())
    ties = int(pool.size - higher - lower) - 1
    return higher + 1, 100.0 * lower / pool.size, ties


def ranked(results: ExamResults) -> list[Candidate]:
    """Graded candidates, best first (ties keep list order)."""
    return sorted(results.graded, key=lambda c: (-c.grade, c.index))  # type: ignore[operator]


def standing(
    results: ExamResults,
    candidate_id: str,
    pass_mark: float = DEFAULT_PASS_MARK,
    neighbours: int = 2,
) -> Standing:
    """Rank, percentile and z-score for one candidate."""
    cand = results.by_id(candidate_id)
    if cand is None:
        raise KeyError(f"Candidate {candidate_id!r} not found")
    st = Standing(candidate=cand)
    if not cand.graded:
        return st
    grade = cand.grade
    assert grade is not None
    pool = np.asarray(results.grades, dtype=float)
    st.rank, st.percentile, st.tied_with = _rank(grade, pool)
    st.out_of = int(pool.size)
    sub = np.asarray(results.filter(cand.discipline).grades, dtype=float)
    st.discipline_rank, st.discipline_percentile, _ = _rank(grade, sub)
    st.discipline_out_of = int(sub.size)
    std = pool.std()
    st.z_score = float((grade - pool.mean()) / std) if std > 0 else 0.0
    st.passed = grade >= pass_mark
    order = ranked(results)
    pos = next(i for i, c in enumerate(order) if c.id == cand.id)
    st.neighbours = order[max(0, pos - neighbours) : pos + neighbours + 1]
    return st


def threshold_for_top(grades: Sequence[float], places: int) -> Optional[float]:
    """Lowest grade still inside the best ``places`` candidates (ties included)."""
    if places <= 0 or not len(grades):
        return None
    ordered = sorted(grades, reverse=True)
    return ordered[min(places, len(ordered)) - 1]


def compare(a: ExamResults, b: ExamResults, pass_mark: float = DEFAULT_PASS_MARK) -> dict:
    """Side-by-side summaries for two result sets."""
    sa, sb = summarize(a.grades, pass_mark), summarize(b.grades, pass_mark)
    out = {"a": sa, "b": sb, "delta": {}}
    if sa and sb:
        for key in ("count", "mean", "median", "std", "min", "max", "pass_rate"):
            out["delta"][key] = getattr(sb, key) - getattr(sa, key)
    return out
