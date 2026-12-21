"""Charts for exam results (matplotlib)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence, Union

import numpy as np

from .models import ExamResults
from .stats import DEFAULT_PASS_MARK, grade_bands, standing, summarize

PALETTE = ["#2563eb", "#e11d48", "#059669", "#d97706", "#7c3aed", "#0891b2"]
INK = "#1f2937"
MUTED = "#6b7280"
GRID = "#e5e7eb"

Bins = Union[int, str]

KINDS = ("histogram", "disciplines", "box", "ecdf", "bands", "dashboard")


def _plt():
    import matplotlib

    if matplotlib.get_backend().lower() not in {"agg"} and not _has_display():
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": GRID,
            "axes.labelcolor": INK,
            "axes.titleweight": "bold",
            "axes.titlesize": 12,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "font.size": 10,
            "legend.frameon": False,
        }
    )
    return plt


def _has_display() -> bool:
    import os
    import sys

    if sys.platform.startswith(("win", "darwin")):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def resolve_bins(grades: Sequence[float], bins: Bins = "auto") -> Union[int, np.ndarray]:
    """Turn a bin spec into something ``ax.hist`` understands.

    * ``"auto"``     – 0.25-point wide bins aligned on quarter marks (readable default)
    * ``"possible"`` – one bin per possible grade (0.01 step) between min and max
    * ``"unique"``   – one bin per distinct grade that occurs
    * an integer     – that many equal-width bins
    """
    arr = np.asarray(grades, dtype=float)
    if arr.size == 0:
        return 10
    if isinstance(bins, int) or (isinstance(bins, str) and bins.isdigit()):
        return max(1, int(bins))
    if bins == "possible":
        return max(1, int(round((arr.max() - arr.min()) / 0.01)) + 1)
    if bins == "unique":
        return max(1, len(np.unique(arr)))
    if bins == "auto":
        lo = np.floor(arr.min() * 4) / 4
        hi = np.ceil(arr.max() * 4) / 4 + 0.25
        return np.arange(lo, hi + 1e-9, 0.25)
    raise ValueError(f"Unknown bins spec {bins!r}: use auto, possible, unique or a number")


def _stat_box(ax, grades: Sequence[float], pass_mark: float) -> None:
    s = summarize(grades, pass_mark)
    if not s:
        return
    modes = ", ".join(f"{m:.2f}" for m in s.modes[:3])
    lines = [
        f"n = {s.count}",
        f"mean   {s.mean:.2f}",
        f"median {s.median:.2f}",
        f"std    {s.std:.2f}",
        f"min    {s.min:.2f}",
        f"max    {s.max:.2f}",
        f"mode   {modes} (×{s.mode_count})",
        f"≥ {pass_mark:g}   {100 * s.pass_rate:.1f}%",
    ]
    ax.text(
        0.02,
        0.97,
        "\n".join(lines),
        transform=ax.transAxes,
        ha="left",
        va="top",
        family="monospace",
        fontsize=8.5,
        color=INK,
        bbox=dict(boxstyle="round,pad=0.5", fc="white", ec=GRID, alpha=0.95),
    )


def plot_histogram(
    results: ExamResults,
    ax=None,
    bins: Bins = "auto",
    pass_mark: float = DEFAULT_PASS_MARK,
    highlight: Optional[str] = None,
    show_stats: bool = True,
):
    plt = _plt()
    ax = ax or plt.subplots(figsize=(10, 5.5))[1]
    grades = results.grades
    ax.hist(grades, bins=resolve_bins(grades, bins), color=PALETTE[0], alpha=0.85, edgecolor="white", linewidth=0.4)
    s = summarize(grades, pass_mark)
    if s:
        ax.axvline(s.mean, color=INK, lw=1.4, ls="-", label=f"mean {s.mean:.2f}")
        ax.axvline(s.median, color=INK, lw=1.4, ls="--", label=f"median {s.median:.2f}")
        ax.axvline(pass_mark, color=PALETTE[1], lw=1.4, ls=":", label=f"pass mark {pass_mark:g}")
    if highlight:
        st = standing(results, highlight, pass_mark)
        if st.candidate.grade is not None:
            ax.axvline(st.candidate.grade, color=PALETTE[3], lw=2.2, label=f"#{highlight}: {st.candidate.grade:.2f} (rank {st.rank}/{st.out_of})")
    ax.set_xlabel("Grade")
    ax.set_ylabel("Candidates")
    ax.set_title("Grade distribution")
    ax.legend(loc="upper right")
    if show_stats:
        _stat_box(ax, grades, pass_mark)
    return ax


def plot_disciplines(results: ExamResults, ax=None, bins: Bins = "auto", pass_mark: float = DEFAULT_PASS_MARK):
    plt = _plt()
    ax = ax or plt.subplots(figsize=(10, 5.5))[1]
    edges = resolve_bins(results.grades, bins)
    for i, d in enumerate(results.disciplines):
        g = results.filter(d).grades
        if not g:
            continue
        s = summarize(g, pass_mark)
        color = PALETTE[i % len(PALETTE)]
        ax.hist(g, bins=edges, histtype="stepfilled", alpha=0.25, color=color)
        ax.hist(g, bins=edges, histtype="step", lw=1.6, color=color, label=f"{d} (n={s.count}, mean {s.mean:.2f})")
        ax.axvline(s.mean, color=color, lw=1.2, ls="--")
    ax.axvline(pass_mark, color=MUTED, lw=1.2, ls=":", label=f"pass mark {pass_mark:g}")
    ax.set_xlabel("Grade")
    ax.set_ylabel("Candidates")
    ax.set_title("Distribution by discipline")
    ax.legend(loc="upper left")
    return ax


def plot_box(results: ExamResults, ax=None, pass_mark: float = DEFAULT_PASS_MARK):
    plt = _plt()
    ax = ax or plt.subplots(figsize=(8, 5))[1]
    names = [d for d in results.disciplines if results.filter(d).grades]
    data = [results.filter(d).grades for d in names]
    labels = ["All"] + names
    data = [results.grades] + data
    parts = ax.violinplot(data, showextrema=False, widths=0.8)
    for i, body in enumerate(parts["bodies"]):
        body.set_facecolor(PALETTE[(i - 1) % len(PALETTE)] if i else MUTED)
        body.set_alpha(0.25)
    ax.boxplot(
        data,
        widths=0.25,
        patch_artist=True,
        medianprops=dict(color=INK, lw=1.6),
        boxprops=dict(facecolor="white", edgecolor=INK),
        whiskerprops=dict(color=INK),
        capprops=dict(color=INK),
        flierprops=dict(marker="o", ms=3, mfc=MUTED, mec="none", alpha=0.6),
    )
    ax.set_xticks(range(1, len(labels) + 1), labels)
    ax.axhline(pass_mark, color=PALETTE[1], lw=1.2, ls=":")
    ax.set_ylabel("Grade")
    ax.set_title("Spread by discipline")
    return ax


def plot_ecdf(results: ExamResults, ax=None, pass_mark: float = DEFAULT_PASS_MARK):
    """Share of candidates scoring at least x."""
    plt = _plt()
    ax = ax or plt.subplots(figsize=(10, 5.5))[1]
    groups = [("All", results.grades, INK)] + [
        (d, results.filter(d).grades, PALETTE[i % len(PALETTE)]) for i, d in enumerate(results.disciplines)
    ]
    for name, g, color in groups:
        if not g:
            continue
        x = np.sort(np.asarray(g))
        y = 1.0 - np.arange(len(x)) / len(x)
        ax.step(x, 100 * y, where="post", color=color, lw=2 if name == "All" else 1.5, label=name)
    ax.axvline(pass_mark, color=MUTED, lw=1.2, ls=":")
    ax.set_xlabel("Grade")
    ax.set_ylabel("% of candidates scoring ≥ grade")
    ax.set_ylim(0, 102)
    ax.set_title("Share of candidates at or above each grade")
    ax.legend(loc="lower left")
    return ax


def plot_bands(results: ExamResults, ax=None, pass_mark: float = DEFAULT_PASS_MARK):
    plt = _plt()
    ax = ax or plt.subplots(figsize=(10, 5))[1]
    bands = grade_bands(results.grades)
    labels = [b[0] for b in bands]
    counts = [b[1] for b in bands]
    colors = [PALETTE[1] if float(lbl.split("–")[0]) < pass_mark else PALETTE[2] for lbl in labels]
    bars = ax.bar(labels, counts, color=colors, alpha=0.85)
    total = sum(counts) or 1
    for bar, n in zip(bars, counts):
        ax.annotate(
            f"{n}\n{100 * n / total:.1f}%",
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
            xytext=(0, 2),
            textcoords="offset points",
        )
    ax.set_ylim(0, max(counts, default=1) * 1.22)
    ax.set_xlabel("Grade band")
    ax.set_ylabel("Candidates")
    ax.set_title("Candidates per grade band")
    ax.tick_params(axis="x", labelrotation=30)
    ax.grid(axis="x", visible=False)
    return ax


def plot_dashboard(results: ExamResults, bins: Bins = "auto", pass_mark: float = DEFAULT_PASS_MARK, highlight: Optional[str] = None):
    plt = _plt()
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    plot_histogram(results, axes[0][0], bins, pass_mark, highlight)
    plot_disciplines(results, axes[0][1], bins, pass_mark)
    plot_bands(results, axes[1][0], pass_mark)
    plot_ecdf(results, axes[1][1], pass_mark)
    fig.suptitle(results.metadata.title(), fontsize=15, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return fig


def make_figure(
    results: ExamResults,
    kind: str = "histogram",
    bins: Bins = "auto",
    pass_mark: float = DEFAULT_PASS_MARK,
    highlight: Optional[str] = None,
):
    """Build one chart and return its ``Figure``."""
    if kind == "dashboard":
        return plot_dashboard(results, bins, pass_mark, highlight)
    plt = _plt()
    fig, ax = plt.subplots(figsize=(10, 5.5) if kind != "box" else (8, 5.5))
    if kind == "histogram":
        plot_histogram(results, ax, bins, pass_mark, highlight)
    elif kind == "disciplines":
        plot_disciplines(results, ax, bins, pass_mark)
    elif kind == "box":
        plot_box(results, ax, pass_mark)
    elif kind == "ecdf":
        plot_ecdf(results, ax, pass_mark)
    elif kind == "bands":
        plot_bands(results, ax, pass_mark)
    else:
        plt.close(fig)
        raise ValueError(f"Unknown chart {kind!r}. Choose from: {', '.join(KINDS)}")
    fig.tight_layout()
    return fig


def save(fig, path: Union[str, Path], dpi: int = 150) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    import matplotlib.pyplot as plt

    plt.close(fig)
    return path


def show() -> None:
    import matplotlib.pyplot as plt

    plt.show()
