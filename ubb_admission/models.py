"""Data model for admission exam results."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Iterator, Optional


class Status(str, Enum):
    """What happened to a candidate's paper."""

    GRADED = "graded"
    ABSENT = "absent"
    ANNULLED = "annulled"
    OTHER = "other"


@dataclass(frozen=True)
class Candidate:
    """One row of the official results table."""

    index: int
    """Row number in the published list (``Nr. crt.``)."""
    id: str
    """Anonymous candidate ID (``Legitimație``)."""
    discipline: str
    """Exam subject chosen by the candidate (``Disciplina``)."""
    grade: Optional[float]
    """Mark out of 10, or ``None`` if the candidate was not graded."""
    status: Status = Status.GRADED
    raw_grade: str = ""
    """The grade cell exactly as it appeared in the source."""

    @property
    def graded(self) -> bool:
        return self.status is Status.GRADED and self.grade is not None


@dataclass
class Metadata:
    """Descriptive information found in the header of the source document."""

    university: str = ""
    faculty: str = ""
    session: str = ""
    exam: str = ""
    source: str = ""

    def title(self) -> str:
        parts = [p for p in (self.faculty, self.session) if p]
        return " · ".join(parts) or (self.source or "Admission results")


@dataclass
class ExamResults:
    """A full results list plus header metadata."""

    candidates: list[Candidate] = field(default_factory=list)
    metadata: Metadata = field(default_factory=Metadata)

    def __iter__(self) -> Iterator[Candidate]:
        return iter(self.candidates)

    def __len__(self) -> int:
        return len(self.candidates)

    @property
    def graded(self) -> list[Candidate]:
        return [c for c in self.candidates if c.graded]

    @property
    def grades(self) -> list[float]:
        return [c.grade for c in self.candidates if c.graded]  # type: ignore[misc]

    @property
    def disciplines(self) -> list[str]:
        """Distinct disciplines, alphabetically (accents ignored)."""
        return sorted({c.discipline for c in self.candidates}, key=_fold)

    def by_id(self, candidate_id: str) -> Optional[Candidate]:
        candidate_id = str(candidate_id).strip()
        for c in self.candidates:
            if c.id == candidate_id:
                return c
        return None

    def filter(self, discipline: Optional[str] = None) -> "ExamResults":
        """Return a copy restricted to one discipline (accent/case-insensitive prefix match)."""
        if not discipline:
            return self
        name = resolve_discipline(discipline, self.disciplines)
        return ExamResults(
            [c for c in self.candidates if c.discipline == name],
            self.metadata,
        )


def _fold(text: str) -> str:
    import unicodedata

    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def resolve_discipline(query: str, available: Iterable[str]) -> str:
    """Match ``query`` against discipline names, ignoring case and diacritics.

    ``"info"`` → ``"Informatică"``, ``"mate"`` → ``"Matematică"``.
    """
    available = list(available)
    q = _fold(query.strip())
    exact = [d for d in available if _fold(d) == q]
    if exact:
        return exact[0]
    prefix = [d for d in available if _fold(d).startswith(q)]
    if len(prefix) == 1:
        return prefix[0]
    if not prefix:
        raise ValueError(
            f"Unknown discipline {query!r}. Available: {', '.join(available) or 'none'}"
        )
    raise ValueError(f"Ambiguous discipline {query!r}: matches {', '.join(prefix)}")
