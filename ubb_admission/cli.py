"""Command-line interface: ``ubb-admission <command> [options]``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__, export, plots
from .models import ExamResults
from .parser import load
from .stats import (
    DEFAULT_PASS_MARK,
    attendance,
    compare,
    grade_bands,
    ranked,
    standing,
    summarize,
    summarize_results,
    threshold_for_top,
)

DEFAULT_INPUT = "rez.pdf"


# ── terminal formatting ────────────────────────────────────────────────────────


def _color_enabled(stream=sys.stdout) -> bool:
    import os

    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


class Style:
    def __init__(self, enabled: bool):
        self.on = enabled

    def _w(self, code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if self.on else s

    def bold(self, s: str) -> str:
        return self._w("1", s)

    def dim(self, s: str) -> str:
        return self._w("2", s)

    def green(self, s: str) -> str:
        return self._w("32", s)

    def red(self, s: str) -> str:
        return self._w("31", s)

    def cyan(self, s: str) -> str:
        return self._w("36", s)

    def yellow(self, s: str) -> str:
        return self._w("33", s)


S = Style(False)


def table(headers: Sequence[str], rows: Sequence[Sequence[object]], align: str = "") -> str:
    """Render a simple box-drawn table. ``align`` is a string of ``l``/``r`` per column."""
    cells = [[str(h) for h in headers]] + [[str(c) for c in r] for r in rows]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    align = (align or "l" + "r" * (len(headers) - 1)).ljust(len(headers), "r")

    def fmt(row, bold=False):
        parts = [c.ljust(w) if a == "l" else c.rjust(w) for c, w, a in zip(row, widths, align)]
        line = " │ ".join(parts)
        return S.bold(line) if bold else line

    sep = "─┼─".join("─" * w for w in widths)
    return "\n".join([fmt(cells[0], True), S.dim(sep)] + [fmt(r) for r in cells[1:]])


def bar(fraction: float, width: int = 30) -> str:
    full = int(round(fraction * width))
    return "█" * full + S.dim("·" * (width - full))


def heading(text: str) -> str:
    return "\n" + S.bold(S.cyan(text)) + "\n"


# ── commands ───────────────────────────────────────────────────────────────────


def cmd_summary(results: ExamResults, args) -> int:
    meta = results.metadata
    print(S.bold(meta.title()))
    if meta.exam:
        print(S.dim(meta.exam))
    att = attendance(results)
    print(heading("Attendance"))
    print(
        table(
            ["Registered", "Graded", "Absent", "Annulled", "Turnout"],
            [[att.registered, att.graded, att.absent, att.annulled, f"{100 * att.turnout:.1f}%"]],
            "rrrrr",
        )
    )

    sums = summarize_results(results, args.pass_mark)
    names = [n for n, s in sums.items() if s]
    print(heading("Statistics"))
    spec = [
        ("Candidates", lambda s: s.count),
        ("Mean", lambda s: f"{s.mean:.2f}"),
        ("Median", lambda s: f"{s.median:.2f}"),
        ("Std. dev.", lambda s: f"{s.std:.2f}"),
        ("Min", lambda s: f"{s.min:.2f}"),
        ("Q1", lambda s: f"{s.q1:.2f}"),
        ("Q3", lambda s: f"{s.q3:.2f}"),
        ("Max", lambda s: f"{s.max:.2f}"),
        ("Most common", lambda s: f"{s.modes[0]:.2f} ×{s.mode_count}"),
        ("Skewness", lambda s: f"{s.skewness:+.2f}"),
        (f"≥ {args.pass_mark:g}", lambda s: f"{100 * s.pass_rate:.1f}%"),
        ("Perfect 10", lambda s: s.perfect),
    ]
    print(table([""] + names, [[label] + [fn(sums[n]) for n in names] for label, fn in spec]))

    print(heading("Grade bands"))
    bands = grade_bands(results.grades)
    total = sum(n for _, n in bands) or 1
    peak = max((n for _, n in bands), default=1) or 1
    for label, n in bands:
        lo = float(label.split("–")[0])
        line = f"{label:>11}  {bar(n / peak)}  {n:>4}  {100 * n / total:5.1f}%"
        print(S.red(line) if lo < args.pass_mark and S.on else line)
    return 0


def cmd_lookup(results: ExamResults, args) -> int:
    code = 0
    for cid in args.ids:
        try:
            st = standing(results, cid, args.pass_mark, neighbours=args.context)
        except KeyError:
            print(S.red(f"✗ Candidate {cid} not found"), file=sys.stderr)
            code = 1
            continue
        c = st.candidate
        print(heading(f"Candidate {c.id}"))
        print(f"  Discipline   {c.discipline}")
        if not c.graded:
            print(f"  Result       {S.yellow(c.raw_grade or c.status.value)} (not ranked)")
            continue
        verdict = S.green("passed") if st.passed else S.red("below pass mark")
        print(f"  Grade        {S.bold(f'{c.grade:.2f}')}  ({verdict}, pass mark {args.pass_mark:g})")
        tie = f", tied with {st.tied_with}" if st.tied_with else ""
        print(f"  Overall      #{st.rank} of {st.out_of}{tie} · top {st.top_percent:.1f}%")
        print(f"  {c.discipline:<12} #{st.discipline_rank} of {st.discipline_out_of}")
        print(f"  Percentile   better than {st.percentile:.1f}% of graded candidates")
        print(f"  z-score      {st.z_score:+.2f} σ from the mean")
        if st.neighbours:
            print(S.dim("\n  Nearby in the ranking:"))
            pool = results.grades
            for n in st.neighbours:
                mark = "▶" if n.id == c.id else " "
                rank = 1 + sum(1 for g in pool if g > n.grade + 1e-9)
                line = f"   {mark} #{rank:<5} {n.id:>6}  {n.discipline:<12} {n.grade:.2f}"
                print(S.bold(line) if n.id == c.id else line)
    return code


def cmd_top(results: ExamResults, args) -> int:
    order = ranked(results)
    rows = []
    prev, prev_rank = None, 0
    for pos, c in enumerate(order, start=1):
        if c.grade != prev:
            prev, prev_rank = c.grade, pos
        if pos > args.n:
            break
        rows.append([prev_rank, c.id, c.discipline, f"{c.grade:.2f}"])
    title = f"Top {args.n}" + (f" · {args.discipline}" if args.discipline else "")
    print(heading(title))
    print(table(["Rank", "ID", "Discipline", "Grade"], rows, "rllr"))
    return 0


def cmd_cutoff(results: ExamResults, args) -> int:
    grades = results.grades
    print(heading("Cut-off grade for N places" + (f" · {args.discipline}" if args.discipline else "")))
    rows = []
    for places in args.places:
        t = threshold_for_top(grades, places)
        if t is None:
            continue
        admitted = sum(1 for g in grades if g >= t)
        rows.append([places, f"{t:.2f}", admitted, f"{100 * places / len(grades):.1f}%"])
    print(table(["Places", "Last grade in", "Candidates ≥ it", "Share of graded"], rows, "rrrr"))
    print(S.dim("\nTies at the cut-off grade can push the admitted count above the number of places."))
    return 0


def _chart_path(out: Optional[str], kind: str) -> Optional[Path]:
    if not out:
        return None
    p = Path(out)
    if p.suffix:
        return p
    return p / f"{kind}.png"


def cmd_plot(results: ExamResults, args) -> int:
    kinds = plots.KINDS if "all" in args.kind else args.kind
    if len(kinds) > 1 and args.output and Path(args.output).suffix:
        print("With several charts, --output must be a folder.", file=sys.stderr)
        return 2
    if not args.output and not args.show:
        args.output = "charts"
    for kind in kinds:
        fig = plots.make_figure(results, kind, args.bins, args.pass_mark, args.highlight)
        path = _chart_path(args.output, kind)
        if path:
            plots.save(fig, path, dpi=args.dpi)
            print(f"{S.green('✓')} {kind:<12} → {path}")
    if args.show:
        plots.show()
    return 0


def cmd_export(results: ExamResults, args) -> int:
    fmt = args.format or (Path(args.output).suffix.lstrip(".").lower() if args.output else "csv")
    out = Path(args.output or f"admission_results.{fmt if fmt != 'markdown' else 'md'}")
    if fmt == "csv":
        export.to_csv(results, out, sort=args.sort)
    elif fmt == "json":
        export.to_json(results, out, args.pass_mark)
    elif fmt in ("md", "markdown"):
        out.write_text(export.to_markdown(results, args.pass_mark), encoding="utf-8")
    else:
        print(f"Unknown format {fmt!r} (csv, json, md)", file=sys.stderr)
        return 2
    print(f"{S.green('✓')} Wrote {len(results)} rows → {out}")
    return 0


def cmd_report(results: ExamResults, args) -> int:
    out_dir = Path(args.output)
    img_dir = out_dir / "charts"
    charts = {}
    titles = {
        "dashboard": "Dashboard",
        "histogram": "Grade distribution",
        "disciplines": "By discipline",
        "box": "Spread by discipline",
        "ecdf": "Share of candidates at or above each grade",
        "bands": "Grade bands",
    }
    for kind in plots.KINDS:
        fig = plots.make_figure(results, kind, args.bins, args.pass_mark)
        plots.save(fig, img_dir / f"{kind}.png", dpi=args.dpi)
        charts[titles[kind]] = f"charts/{kind}.png"
    md = export.to_markdown(results, args.pass_mark, charts=charts, top=args.top)
    (out_dir / "report.md").write_text(md, encoding="utf-8")
    export.to_csv(results, out_dir / "results.csv")
    export.to_json(results, out_dir / "results.json", args.pass_mark)
    print(f"{S.green('✓')} Report written to {out_dir / 'report.md'}")
    print(S.dim(f"  + {len(charts)} charts, results.csv, results.json"))
    return 0


def cmd_compare(_results: ExamResults, args) -> int:
    a, b = load(args.first), load(args.second)
    if args.discipline:
        a, b = a.filter(args.discipline), b.filter(args.discipline)
    res = compare(a, b, args.pass_mark)
    sa, sb = res["a"], res["b"]
    if not (sa and sb):
        print("One of the files has no graded candidates.", file=sys.stderr)
        return 1
    print(heading(f"{a.metadata.source}  vs  {b.metadata.source}"))
    rows = []
    for key, label, fmt in [
        ("count", "Graded", "{:.0f}"),
        ("mean", "Mean", "{:.2f}"),
        ("median", "Median", "{:.2f}"),
        ("std", "Std. dev.", "{:.2f}"),
        ("min", "Min", "{:.2f}"),
        ("max", "Max", "{:.2f}"),
        ("pass_rate", f"≥ {args.pass_mark:g}", "{:.1%}"),
    ]:
        va, vb, d = getattr(sa, key), getattr(sb, key), res["delta"][key]
        delta = ("+" if d >= 0 else "") + (fmt.format(d))
        rows.append([label, fmt.format(va), fmt.format(vb), delta])
    print(table(["", a.metadata.source, b.metadata.source, "Δ"], rows))
    return 0


def cmd_stats_json(results: ExamResults, args) -> int:
    data = export.to_dict(results, args.pass_mark, include_candidates=False)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


# ── argument parsing ───────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-i", "--input", default=DEFAULT_INPUT, help="results file: .pdf, .csv, .json or .txt (default: rez.pdf)")
    common.add_argument("-d", "--discipline", help="only this discipline (e.g. 'info', 'mate'; accents and case ignored)")
    common.add_argument("-p", "--pass-mark", type=float, default=DEFAULT_PASS_MARK, help="minimum passing grade (default: 5.0)")
    common.add_argument("--no-color", action="store_true", help="disable coloured output")

    chart = argparse.ArgumentParser(add_help=False)
    chart.add_argument("--bins", default="auto", help="histogram bins: auto (0.25 wide), possible (0.01 step), unique, or a number")
    chart.add_argument("--dpi", type=int, default=150, help="image resolution (default: 150)")

    p = argparse.ArgumentParser(
        prog="ubb-admission",
        description="Analyse UBB FMI admission exam results: statistics, rankings, charts and reports.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", metavar="<command>")

    s = sub.add_parser("summary", parents=[common], help="attendance, statistics and grade bands (default)")
    s.set_defaults(func=cmd_summary)

    s = sub.add_parser("lookup", parents=[common], help="rank, percentile and z-score for candidate IDs")
    s.add_argument("ids", nargs="+", help="candidate ID(s) (Legitimație)")
    s.add_argument("-c", "--context", type=int, default=2, help="neighbours to show above and below (default: 2)")
    s.set_defaults(func=cmd_lookup)

    s = sub.add_parser("top", parents=[common], help="best N candidates")
    s.add_argument("-n", type=int, default=10, help="how many (default: 10)")
    s.set_defaults(func=cmd_top)

    s = sub.add_parser("cutoff", parents=[common], help="last admitted grade for a given number of places")
    s.add_argument("places", nargs="+", type=int, help="number(s) of available places")
    s.set_defaults(func=cmd_cutoff)

    s = sub.add_parser("plot", parents=[common, chart], help="draw charts to PNG/SVG/PDF or a window")
    s.add_argument(
        "-k", "--kind", nargs="+", default=["histogram"], choices=list(plots.KINDS) + ["all"],
        help="chart(s) to draw (default: histogram)",
    )
    s.add_argument("-o", "--output", help="file (single chart) or folder (default: charts/)")
    s.add_argument("--show", action="store_true", help="open an interactive window")
    s.add_argument("--highlight", metavar="ID", help="mark a candidate on the histogram")
    s.set_defaults(func=cmd_plot)

    s = sub.add_parser("export", parents=[common], help="write results to CSV, JSON or Markdown")
    s.add_argument("-o", "--output", help="output file (default: admission_results.<format>)")
    s.add_argument("-f", "--format", choices=["csv", "json", "md", "markdown"], help="defaults to the output file's extension, else csv")
    s.add_argument("--sort", choices=["grade", "index", "id"], default="grade", help="CSV row order (default: grade)")
    s.set_defaults(func=cmd_export)

    s = sub.add_parser("report", parents=[common, chart], help="full Markdown report with every chart")
    s.add_argument("-o", "--output", default="report", help="output folder (default: report/)")
    s.add_argument("--top", type=int, default=10, help="rows in the top-N table (default: 10, 0 to hide)")
    s.set_defaults(func=cmd_report)

    s = sub.add_parser("compare", parents=[common], help="compare two result files (e.g. July vs September)")
    s.add_argument("first")
    s.add_argument("second")
    s.set_defaults(func=cmd_compare)

    s = sub.add_parser("stats", parents=[common], help="statistics as JSON on stdout")
    s.set_defaults(func=cmd_stats_json)

    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass

    parser = build_parser()
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version"):
        argv = ["summary"] + argv
    args = parser.parse_args(argv)

    global S
    S = Style(_color_enabled() and not getattr(args, "no_color", False))

    try:
        results = None
        if args.command != "compare":
            results = load(args.input)
            if args.discipline:
                results = results.filter(args.discipline)
                args.discipline = results.disciplines[0] if results.disciplines else args.discipline
        return args.func(results, args)
    except (FileNotFoundError, ValueError) as e:
        print(S.red(f"error: {e}"), file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
