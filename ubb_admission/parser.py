"""Turn the official results PDF (or an exported CSV/JSON) into :class:`ExamResults`."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Union

from .models import Candidate, ExamResults, Metadata, Status, _fold

PathLike = Union[str, Path]

# "<row> <id> <discipline...> <grade-or-status>"
ROW_RE = re.compile(
    r"^\s*(?P<index>\d+)\s+(?P<id>\d+)\s+(?P<discipline>\D+?)\s+(?P<grade>\d{1,2}[.,]\d{1,2}|\d{1,2}|[^\W\d_][\w.\-]*)\s*$"
)

ABSENT_WORDS = {"absent", "absenta", "abs", "neprezentat", "neprezentata"}
ANNULLED_WORDS = {"anulat", "anulata", "eliminat", "eliminata", "frauda", "descalificat"}


def parse_grade(cell: str) -> tuple[float | None, Status]:
    """Interpret a grade cell. Returns ``(grade, status)``."""
    token = cell.strip()
    number = token.replace(",", ".")
    try:
        value = float(number)
    except ValueError:
        word = _fold(token).rstrip(".")
        if word in ABSENT_WORDS:
            return None, Status.ABSENT
        if word in ANNULLED_WORDS:
            return None, Status.ANNULLED
        return None, Status.OTHER
    if not 0 <= value <= 10:
        return None, Status.OTHER
    return value, Status.GRADED


def parse_metadata(text: str) -> Metadata:
    meta = Metadata()
    for raw in text.splitlines()[:40]:
        line = raw.strip()
        low = _fold(line)
        if not meta.university and low.startswith("universitatea"):
            meta.university = line
        elif not meta.faculty and low.startswith("facultatea"):
            meta.faculty = line
        elif not meta.session and low.startswith("comisia de admitere"):
            meta.session = line.split(",", 1)[-1].strip() if "," in line else line
        elif not meta.exam and low.startswith("rezultatele"):
            meta.exam = line
    return meta


def parse_text(text: str) -> ExamResults:
    """Parse the plain text of a results document.

    Lines that are not result rows (titles, table headers, page numbers) are ignored.
    """
    candidates: list[Candidate] = []
    for raw in text.splitlines():
        m = ROW_RE.match(raw)
        if not m:
            continue
        grade, status = parse_grade(m["grade"])
        candidates.append(
            Candidate(
                index=int(m["index"]),
                id=m["id"],
                discipline=m["discipline"].strip(),
                grade=grade,
                status=status,
                raw_grade=m["grade"],
            )
        )
    return ExamResults(candidates, parse_metadata(text))


def extract_pdf_text(path: PathLike) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:  # pragma: no cover - fallback for old installs
        from PyPDF2 import PdfReader  # type: ignore[no-redef]

    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _load_table(rows: list[dict]) -> list[Candidate]:
    def pick(row: dict, *names: str) -> str:
        folded = {_fold(k).replace(".", "").replace(" ", ""): v for k, v in row.items()}
        for n in names:
            if n in folded and folded[n] is not None:
                return str(folded[n])
        return ""

    out = []
    for i, row in enumerate(rows, start=1):
        cell = pick(row, "nota", "grade", "rawgrade")
        status_cell = pick(row, "status")
        grade, status = parse_grade(cell) if cell else (None, Status.OTHER)
        if status_cell and grade is None:
            try:
                status = Status(status_cell)
            except ValueError:
                pass
        index = pick(row, "nrcrt", "index") or str(i)
        out.append(
            Candidate(
                index=int(float(index)),
                id=pick(row, "legitimatie", "id"),
                discipline=pick(row, "disciplina", "discipline"),
                grade=grade,
                status=status,
                raw_grade=cell,
            )
        )
    return out


def load(path: PathLike) -> ExamResults:
    """Load results from a ``.pdf``, ``.txt``, ``.csv`` or ``.json`` file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"No such file: {path}")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        results = parse_text(extract_pdf_text(path))
    elif suffix == ".txt":
        results = parse_text(path.read_text(encoding="utf-8"))
    elif suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            results = ExamResults(_load_table(list(csv.DictReader(fh))))
    elif suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["candidates"] if isinstance(data, dict) else data
        meta = Metadata(**data.get("metadata", {})) if isinstance(data, dict) else Metadata()
        results = ExamResults(_load_table(rows), meta)
    else:
        raise ValueError(f"Unsupported file type {suffix!r} (use .pdf, .txt, .csv or .json)")
    results.metadata.source = path.name
    if not results.candidates:
        raise ValueError(
            f"No result rows found in {path.name}. The parser expects rows like "
            "'12 1015 Matematică 9.50'."
        )
    return results
