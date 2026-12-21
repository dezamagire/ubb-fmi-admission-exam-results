import json
from pathlib import Path

import pytest

from ubb_admission import Status, load, parse_text, standing, summarize
from ubb_admission.cli import main
from ubb_admission.export import to_csv, to_json, to_markdown
from ubb_admission.models import resolve_discipline
from ubb_admission.parser import parse_grade
from ubb_admission.stats import attendance, grade_bands, ranked, threshold_for_top

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "rez.pdf"

SAMPLE = """\
1
Universitatea Babeș-Bolyai Cluj-Napoca
Facultatea de Matematică și Informatică
Comisia de admitere, nivel licență, iulie 2024
Rezultatele obținute la proba scrisă din 19 iulie 2024
Nr. crt. Legitimație Disciplina Nota
1 1001 Informatică 6.89
2 1002 Informatică 8.62
3 1003 Matematică 9,50
4 1004 Matematică Absent
5 1005 Informatică Anulat
6 1006 Matematică aplicată 10.00
7 1007 Informatică 8.62
2
8 1008 Matematică 4.10
"""


@pytest.fixture()
def sample():
    return parse_text(SAMPLE)


# ── parsing ───────────────────────────────────────────────────────────────────


def test_parse_rows_and_statuses(sample):
    assert len(sample) == 8
    assert [c.status for c in sample][:5] == [
        Status.GRADED, Status.GRADED, Status.GRADED, Status.ABSENT, Status.ANNULLED,
    ]
    assert sample.by_id("1003").grade == 9.5  # comma decimal
    assert sample.by_id("1006").discipline == "Matematică aplicată"  # multi-word
    assert sample.by_id("1004").grade is None


def test_page_numbers_and_headers_ignored(sample):
    assert [c.index for c in sample] == list(range(1, 9))


def test_metadata(sample):
    m = sample.metadata
    assert m.university.startswith("Universitatea Babeș-Bolyai")
    assert m.session == "nivel licență, iulie 2024"
    assert "19 iulie 2024" in m.exam


@pytest.mark.parametrize(
    "cell,expected",
    [
        ("7.25", (7.25, Status.GRADED)),
        ("7,25", (7.25, Status.GRADED)),
        ("10", (10.0, Status.GRADED)),
        ("Absent", (None, Status.ABSENT)),
        ("ABSENTĂ", (None, Status.ABSENT)),
        ("Eliminat", (None, Status.ANNULLED)),
        ("12.00", (None, Status.OTHER)),
        ("???", (None, Status.OTHER)),
    ],
)
def test_parse_grade(cell, expected):
    assert parse_grade(cell) == expected


def test_resolve_discipline():
    names = ["Informatică", "Matematică", "Matematică aplicată"]
    assert resolve_discipline("info", names) == "Informatică"
    assert resolve_discipline("MATEMATICA", names) == "Matematică"
    with pytest.raises(ValueError, match="Ambiguous"):
        resolve_discipline("mat", names)
    with pytest.raises(ValueError, match="Unknown"):
        resolve_discipline("fizica", names)


# ── statistics ────────────────────────────────────────────────────────────────


def test_summary_basic():
    s = summarize([5, 6, 7, 8, 9], pass_mark=7)
    assert s.mean == 7 and s.median == 7 and s.min == 5 and s.max == 9
    assert s.passed == 3 and s.pass_rate == pytest.approx(0.6)
    assert summarize([]) is None


def test_mode_handles_float_rounding():
    # 8.56 * 100 == 855.9999… — the old int() truncation got this wrong
    s = summarize([8.56, 8.56, 8.55])
    assert s.modes == [8.56] and s.mode_count == 2


def test_attendance(sample):
    a = attendance(sample)
    assert (a.registered, a.graded, a.absent, a.annulled) == (8, 6, 1, 1)


def test_competition_ranking(sample):
    st = standing(sample, "1002")
    other = standing(sample, "1007")
    assert st.rank == other.rank == 3  # 10.00, 9.50, then two tied 8.62s
    assert st.tied_with == 1
    assert standing(sample, "1006").rank == 1
    assert standing(sample, "1004").rank is None  # absent: not ranked
    with pytest.raises(KeyError):
        standing(sample, "nope")


def test_ranked_order(sample):
    assert [c.id for c in ranked(sample)][:2] == ["1006", "1003"]


def test_grade_bands():
    bands = dict(grade_bands([4.99, 5.0, 5.5, 9.99, 10.0]))
    assert bands["4.00–4.99"] == 1
    assert bands["5.00–5.99"] == 2
    assert bands["9.00–9.99"] == 1
    assert bands["10.00"] == 1
    assert "0.00–0.99" not in bands  # leading empty bands trimmed


def test_threshold_for_top():
    assert threshold_for_top([9, 8, 8, 7], 2) == 8
    assert threshold_for_top([9, 8], 10) == 8
    assert threshold_for_top([], 3) is None


def test_filter(sample):
    info = sample.filter("info")
    assert {c.discipline for c in info} == {"Informatică"}


# ── export round-trips ────────────────────────────────────────────────────────


def test_csv_roundtrip(sample, tmp_path):
    p = to_csv(sample, tmp_path / "r.csv")
    back = load(p)
    assert len(back) == len(sample)
    assert back.by_id("1004").status is Status.ABSENT
    assert sorted(back.grades) == sorted(sample.grades)


def test_json_roundtrip(sample, tmp_path):
    p = to_json(sample, tmp_path / "r.json")
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["attendance"]["absent"] == 1
    back = load(p)
    assert back.metadata.faculty == sample.metadata.faculty
    assert sorted(back.grades) == sorted(sample.grades)


def test_markdown(sample):
    md = to_markdown(sample, top=3)
    assert "## Summary statistics" in md and "| 1 | 1006 |" in md


# ── against the bundled July 2024 PDF ─────────────────────────────────────────


@pytest.mark.skipif(not PDF.exists(), reason="rez.pdf not present")
def test_real_pdf():
    r = load(PDF)
    a = attendance(r)
    assert a.registered == 1494
    assert (a.graded, a.absent, a.annulled) == (1474, 19, 1)
    assert r.disciplines == ["Informatică", "Matematică"]
    s = summarize(r.grades)
    assert s.mean == pytest.approx(7.2692, abs=1e-3)
    assert s.median == pytest.approx(7.43)
    assert (s.min, s.max) == (2.31, 10.0)


# ── CLI smoke tests ───────────────────────────────────────────────────────────


@pytest.fixture()
def sample_file(tmp_path):
    p = tmp_path / "sample.txt"
    p.write_text(SAMPLE, encoding="utf-8")
    return p


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["summary", "-d", "info"],
        ["lookup", "1002", "1004"],
        ["top", "-n", "3"],
        ["cutoff", "2", "4"],
        ["stats"],
    ],
)
def test_cli_text_commands(sample_file, argv, capsys):
    cmd = argv[:1] or []
    rest = argv[1:]
    assert main(cmd + ["-i", str(sample_file)] + rest) == 0
    assert capsys.readouterr().out


def test_cli_lookup_missing(sample_file):
    assert main(["lookup", "-i", str(sample_file), "424242"]) == 1


def test_cli_bad_discipline(sample_file):
    assert main(["summary", "-i", str(sample_file), "-d", "chimie"]) == 2


def test_cli_missing_file(tmp_path):
    assert main(["-i", str(tmp_path / "nope.pdf")]) == 2


def test_cli_plot_and_report(sample_file, tmp_path):
    out = tmp_path / "charts"
    assert main(["plot", "-i", str(sample_file), "-k", "all", "-o", str(out)]) == 0
    assert {p.stem for p in out.glob("*.png")} == {
        "histogram", "disciplines", "box", "ecdf", "bands", "dashboard",
    }
    assert main(["plot", "-i", str(sample_file), "--highlight", "1002", "-o", str(tmp_path / "h.svg")]) == 0
    assert (tmp_path / "h.svg").exists()

    rep = tmp_path / "report"
    assert main(["report", "-i", str(sample_file), "-o", str(rep)]) == 0
    assert (rep / "report.md").exists() and (rep / "results.csv").exists()


def test_cli_export_and_compare(sample_file, tmp_path):
    csv_path = tmp_path / "out.csv"
    assert main(["export", "-i", str(sample_file), "-o", str(csv_path)]) == 0
    assert main(["compare", str(sample_file), str(csv_path)]) == 0
