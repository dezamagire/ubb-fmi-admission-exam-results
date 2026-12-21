"""Analyse Babeș-Bolyai University (FMI) admission exam results."""

__version__ = "2.0.0"

from .models import Candidate, ExamResults, Metadata, Status  # noqa: E402
from .parser import load, parse_text  # noqa: E402
from .stats import attendance, grade_bands, ranked, standing, summarize, summarize_results  # noqa: E402

__all__ = [
    "Candidate",
    "ExamResults",
    "Metadata",
    "Status",
    "load",
    "parse_text",
    "attendance",
    "grade_bands",
    "ranked",
    "standing",
    "summarize",
    "summarize_results",
]
