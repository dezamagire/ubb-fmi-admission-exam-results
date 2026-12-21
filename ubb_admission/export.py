"""Write results and statistics to CSV, JSON and Markdown."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path
from typing import Optional, Union

from .models import ExamResults
from .stats import (
    DEFAULT_PASS_MARK,
    attendance,
    grade_bands,
    ranked,
    summarize_results,
)

PathLike = Union[str, Path]

CSV_HEADER = ["Nr. crt.", "Legitimație", "Disciplina", "Nota", "Status", "Rank"]


def _rows(results: ExamResults, sort: str = "grade"):
    order = ranked(results)
    rank_of: dict[str, int] = {}
    prev, prev_rank = None, 0
    for pos, c in enumerate(order, start=1):
        if c.grade != prev:
            prev, prev_rank = c.grade, pos
        rank_of[c.id] = prev_rank
    if sort == "grade":
        rest = [c for c in results if not c.graded]
        rows = order + rest
    elif sort == "index":
        rows = sorted(results, key=lambda c: c.index)
    elif sort == "id":
        rows = sorted(results, key=lambda c: (len(c.id), c.id))
    else:
        raise ValueError("sort must be one of: grade, index, id")
    return rows, rank_of


def to_csv(results: ExamResults, path: PathLike, sort: str = "grade") -> Path:
    path = Path(path)
    rows, rank_of = _rows(results, sort)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(CSV_HEADER)
        for c in rows:
            grade = f"{c.grade:.2f}" if c.grade is not None else c.raw_grade
            w.writerow([c.index, c.id, c.discipline, grade, c.status.value, rank_of.get(c.id, "")])
    return path


def to_dict(results: ExamResults, pass_mark: float = DEFAULT_PASS_MARK, include_candidates: bool = True) -> dict:
    summaries = summarize_results(results, pass_mark)
    data: dict = {
        "metadata": asdict(results.metadata),
        "pass_mark": pass_mark,
        "attendance": attendance(results).as_dict(),
        "summary": {k: (v.as_dict() if v else None) for k, v in summaries.items()},
        "bands": {
            name: dict(grade_bands(results.filter(name if name != "All" else None).grades))
            for name in summaries
        },
    }
    if include_candidates:
        rows, rank_of = _rows(results, "index")
        data["candidates"] = [
            {
                "index": c.index,
                "id": c.id,
                "discipline": c.discipline,
                "grade": c.grade,
                "status": c.status.value,
                "raw_grade": c.raw_grade,
                "rank": rank_of.get(c.id),
            }
            for c in rows
        ]
    return data


def to_json(results: ExamResults, path: PathLike, pass_mark: float = DEFAULT_PASS_MARK) -> Path:
    path = Path(path)
    path.write_text(json.dumps(to_dict(results, pass_mark), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def to_markdown(
    results: ExamResults,
    pass_mark: float = DEFAULT_PASS_MARK,
    charts: Optional[dict[str, str]] = None,
    top: int = 10,
) -> str:
    """A self-contained Markdown report. ``charts`` maps a title to an image path."""
    meta = results.metadata
    att = attendance(results)
    summaries = summarize_results(results, pass_mark)
    out: list[str] = []
    out.append(f"# {meta.title()}")
    sub = " · ".join(p for p in (meta.university, meta.exam, meta.source) if p)
    if sub:
        out.append(f"\n_{sub}_")

    out.append("\n## Attendance\n")
    out.append("| Registered | Graded | Absent | Annulled | Turnout |")
    out.append("|---:|---:|---:|---:|---:|")
    out.append(f"| {att.registered} | {att.graded} | {att.absent} | {att.annulled} | {_pct(att.turnout)} |")

    out.append("\n## Summary statistics\n")
    names = list(summaries)
    out.append("| | " + " | ".join(names) + " |")
    out.append("|---|" + "---:|" * len(names))
    rows = [
        ("Candidates", lambda s: str(s.count)),
        ("Mean", lambda s: f"{s.mean:.2f}"),
        ("Median", lambda s: f"{s.median:.2f}"),
        ("Std. deviation", lambda s: f"{s.std:.2f}"),
        ("Min", lambda s: f"{s.min:.2f}"),
        ("Q1 (25%)", lambda s: f"{s.q1:.2f}"),
        ("Q3 (75%)", lambda s: f"{s.q3:.2f}"),
        ("Max", lambda s: f"{s.max:.2f}"),
        ("Most common", lambda s: ", ".join(f"{m:.2f}" for m in s.modes[:3]) + f" (×{s.mode_count})"),
        ("Skewness", lambda s: f"{s.skewness:+.2f}"),
        (f"≥ {pass_mark:g}", lambda s: f"{s.passed} ({_pct(s.pass_rate)})"),
        ("Perfect 10", lambda s: str(s.perfect)),
    ]
    for label, fn in rows:
        out.append(f"| {label} | " + " | ".join(fn(summaries[n]) if summaries[n] else "–" for n in names) + " |")

    out.append("\n## Grade bands\n")
    band_sets = {n: dict(grade_bands(results.filter(n if n != "All" else None).grades)) for n in names}
    labels = [b for b, _ in grade_bands(results.grades)]
    out.append("| Band | " + " | ".join(names) + " |")
    out.append("|---|" + "---:|" * len(names))
    for b in labels:
        out.append(f"| {b} | " + " | ".join(str(band_sets[n].get(b, 0)) for n in names) + " |")

    if top:
        out.append(f"\n## Top {top}\n")
        out.append("| # | ID | Discipline | Grade |")
        out.append("|---:|---|---|---:|")
        for pos, c in enumerate(ranked(results)[:top], start=1):
            out.append(f"| {pos} | {c.id} | {c.discipline} | {c.grade:.2f} |")

    if charts:
        out.append("\n## Charts\n")
        for title, img in charts.items():
            out.append(f"### {title}\n\n![{title}]({img})\n")

    out.append("\n---\n_Generated by [ubb-admission](https://github.com/dezamagire/ubb-fmi-admission-exam-results)._\n")
    return "\n".join(out)
