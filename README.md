<div align="center">

# 🎓 UBB FMI Admission Results Analyzer

**Turn the official PDF of admission exam results from Babeș-Bolyai University's<br>Faculty of Mathematics and Computer Science into statistics, rankings, charts and reports.**

[![tests](https://github.com/dezamagire/ubb-fmi-admission-exam-results/actions/workflows/tests.yml/badge.svg)](https://github.com/dezamagire/ubb-fmi-admission-exam-results/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
![Dependencies](https://img.shields.io/badge/deps-pypdf%20·%20numpy%20·%20matplotlib-informational)

[Quick start](#-quick-start) •
[Commands](#-commands) •
[Charts](#-charts) •
[Python API](#-python-api) •
[How it works](#-how-it-works) •
[July 2024 at a glance](#-july-2024-at-a-glance)

<img src="docs/images/dashboard.png" alt="Dashboard of the July 2024 results" width="100%">

</div>

---

## ✨ Features

| | |
|---|---|
| 📄 **Robust PDF parsing** | Reads every row of the official table, keeps **absent** and **annulled** candidates instead of silently dropping them, and ignores page numbers and headers. Handles `7,25`-style decimals and discipline names with more than one word. |
| 📊 **Full statistics** | Mean, median, standard deviation, quartiles, P10/P90, skewness, most common grade, pass rate and perfect 10s. Shown overall **and per discipline**. |
| 🏆 **Rankings** | Look up any candidate ID: overall rank, rank within the discipline, percentile, z-score and the candidates just above and below. Tied grades share a rank. |
| ✂️ **Cut-off estimator** | "If there are *N* places, what's the last grade that gets in?", with ties taken into account. |
| 📈 **Six chart types** | Histogram, per-discipline overlay, violin and box plot, "share scoring at least x" curve, grade bands, and a 2×2 dashboard. Save as PNG, SVG or PDF, or open an interactive window. |
| 📝 **Reports & exports** | One command writes a Markdown report with every chart, plus CSV and JSON. Exported files can be loaded back in for analysis. |
| 🔀 **Session comparison** | Compare two result files side by side, for example July against September. |
| 🎯 **Discipline filter** | `-d info` or `-d mate` on any command. Case and diacritics are ignored. |
| 🧪 **Tested** | 35 pytest tests, plus CI on Linux and Windows for Python 3.10, 3.12 and 3.14. |

---

## 🚀 Quick start

```bash
git clone https://github.com/dezamagire/ubb-fmi-admission-exam-results.git
cd ubb-fmi-admission-exam-results
pip install -e .          # installs the `ubb-admission` command
ubb-admission             # summary of the bundled rez.pdf
```

Don't want to install? This works too:

```bash
pip install -r requirements.txt
python -m ubb_admission   # or: python main.py
```

<details>
<summary><b>Example output</b></summary>

```text
Facultatea de Matematică și Informatică · nivel licență, iulie 2024
Rezultatele obținute la proba scrisă din 19 iulie 2024

Attendance

Registered │ Graded │ Absent │ Annulled │ Turnout
───────────┼────────┼────────┼──────────┼────────
      1494 │   1474 │     19 │        1 │   98.7%

Statistics

            │      All │ Informatică │ Matematică
────────────┼──────────┼─────────────┼───────────
Candidates  │     1474 │        1032 │        442
Mean        │     7.27 │        7.34 │       7.09
Median      │     7.43 │        7.50 │       7.17
Std. dev.   │     1.31 │        1.13 │       1.65
Min         │     2.31 │        2.62 │       2.31
Q1          │     6.46 │        6.62 │       5.96
Q3          │     8.23 │        8.18 │       8.44
Max         │    10.00 │        9.62 │      10.00
Most common │ 7.75 ×28 │    8.00 ×21 │   8.56 ×14
Skewness    │    -0.62 │       -0.66 │      -0.37
≥ 5         │    94.5% │       96.7% │      89.4%
Perfect 10  │        3 │           0 │          3

Grade bands

  2.00–2.99  ······························     5    0.3%
  3.00–3.99  ██····························    22    1.5%
  4.00–4.99  ████··························    54    3.7%
  5.00–5.99  ███████████···················   158   10.7%
  6.00–6.99  ███████████████████████·······   321   21.8%
  7.00–7.99  ██████████████████████████████   423   28.7%
  8.00–8.99  ███████████████████████████···   386   26.2%
  9.00–9.99  ███████·······················   102    6.9%
      10.00  ······························     3    0.2%
```

</details>

---

## 🧰 Commands

```text
ubb-admission <command> [options]
```

| Command | What it does |
|---|---|
| `summary` | Attendance, statistics table and grade bands. **Runs by default.** |
| `lookup ID [ID …]` | Rank, percentile, z-score and nearby candidates for one or more IDs |
| `top -n N` | The best *N* candidates |
| `cutoff N [N …]` | The last grade admitted for *N* places |
| `plot` | Draws charts to files or to a window |
| `export` | Writes results to CSV, JSON or Markdown |
| `report` | Writes a folder with a Markdown report, every chart, CSV and JSON |
| `compare A B` | Compares two result files side by side |
| `stats` | Prints all statistics as JSON (for scripts and `jq`) |

**Options shared by every command**

| Option | Default | |
|---|---|---|
| `-i, --input FILE` | `rez.pdf` | The results file: `.pdf`, `.csv`, `.json` or `.txt` |
| `-d, --discipline NAME` | all | Restrict to one discipline. Prefixes work (`info`, `mate`), and case and accents are ignored |
| `-p, --pass-mark X` | `5.0` | The grade counted as passing |
| `--no-color` | | Plain output (`NO_COLOR` is also respected) |

### 🔎 `lookup`: where does a candidate stand?

```console
$ ubb-admission lookup 1015

Candidate 1015

  Discipline   Matematică
  Grade        9.50  (passed, pass mark 5)
  Overall      #31 of 1474, tied with 5 · top 2.1%
  Matematică   #28 of 442
  Percentile   better than 97.6% of graded candidates
  z-score      +1.70 σ from the mean

  Nearby in the ranking:
     #28      1363  Matematică   9.56
     #28      2452  Informatică  9.56
   ▶ #31      1015  Matematică   9.50
     #31      1731  Matematică   9.50
     #31      1948  Matematică   9.50
```

You can pass several IDs at once. Use `-c 5` to show more neighbours. Absent or annulled candidates are reported as such, and they are not ranked.

### 🏆 `top` and ✂️ `cutoff`

```console
$ ubb-admission top -n 5 -d mate
$ ubb-admission cutoff 300 600 900

Places │ Last grade in │ Candidates ≥ it │ Share of graded
───────┼───────────────┼─────────────────┼────────────────
   300 │          8.38 │             300 │           20.4%
   600 │          7.75 │             615 │           40.7%
   900 │          7.02 │             900 │           61.1%
```

> [!NOTE]
> `cutoff` is a what-if tool. It looks only at the written exam grade. It does not know about the real admission rules: places split by funding or line of study, applicants' preferences, tie-breakers, or candidates who withdraw.

### 📈 `plot`

```bash
ubb-admission plot                                  # histogram → charts/histogram.png
ubb-admission plot -k all -o charts/                # all six charts
ubb-admission plot -k dashboard -o dash.pdf         # vector PDF
ubb-admission plot -k disciplines box --show        # interactive windows
ubb-admission plot --highlight 1015 -o me.png       # mark a candidate on the histogram
ubb-admission plot --bins possible                  # one bin per 0.01 (as the original script did)
```

| Option | |
|---|---|
| `-k, --kind` | `histogram` `disciplines` `box` `ecdf` `bands` `dashboard` `all` (you can give several) |
| `-o, --output` | A file for a single chart, or a folder. The extension sets the format (`.png` `.svg` `.pdf`) |
| `--bins` | `auto` (0.25-point bins), `possible` (one bin per 0.01 step), `unique` (one bin per distinct grade), or a number |
| `--highlight ID` | Draws a line at that candidate's grade, labelled with their rank |
| `--show` | Opens a matplotlib window |
| `--dpi` | Image resolution (default: 150) |

### 📝 `export` and `report`

```bash
ubb-admission export                       # admission_results.csv, best grade first
ubb-admission export -o results.json       # format comes from the extension
ubb-admission export --sort index          # keep the original row order
ubb-admission report -o report/            # report.md + charts/ + results.csv + results.json
```

The CSV includes the original columns (`Nr. crt.`, `Legitimație`, `Disciplina`, `Nota`) plus `Status` and `Rank`. The JSON file also includes the metadata, attendance, per-discipline summaries and grade bands.

### 🔀 `compare`

```bash
ubb-admission compare july.pdf september.pdf          # everyone
ubb-admission compare july.pdf september.pdf -d info  # Informatică only
```

This prints graded count, mean, median, standard deviation, min, max and pass rate for both files, plus the difference (Δ) for each.

---

## 🖼️ Charts

<table>
<tr>
<td width="50%"><img src="docs/images/histogram.png" alt="Histogram"><br><sub><b>histogram</b>: the grade distribution with mean, median, pass mark and a box of statistics</sub></td>
<td width="50%"><img src="docs/images/disciplines.png" alt="By discipline"><br><sub><b>disciplines</b>: Informatică and Matematică overlaid on the same bins</sub></td>
</tr>
<tr>
<td><img src="docs/images/box.png" alt="Box plot"><br><sub><b>box</b>: violin and box plot of the spread in each discipline</sub></td>
<td><img src="docs/images/ecdf.png" alt="ECDF"><br><sub><b>ecdf</b>: the share of candidates scoring at least <i>x</i>. Read it as "what % beat this grade?"</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/images/bands.png" alt="Grade bands"><br><sub><b>bands</b>: candidates per whole-point band. Bands below the pass mark are shown in red</sub></td>
</tr>
</table>

---

## 🐍 Python API

Everything the CLI does is also available as a library:

```python
from ubb_admission import load, summarize, standing, attendance
from ubb_admission.plots import make_figure, save

results = load("rez.pdf")              # also .csv / .json / .txt
info = results.filter("info")          # → Informatică only

s = summarize(info.grades, pass_mark=5)
print(f"{s.count} graded, mean {s.mean:.2f}, {s.pass_rate:.1%} passed")

me = standing(results, "1015")
print(me.rank, me.out_of, me.percentile, me.z_score)

print(attendance(results).absent)      # 19

save(make_figure(results, "dashboard"), "dashboard.png")
```

| Object | Description |
|---|---|
| `ExamResults` | A list of `Candidate`s plus `Metadata`. Provides `.grades`, `.graded`, `.disciplines`, `.by_id()` and `.filter()` |
| `Candidate` | `index`, `id`, `discipline`, `grade` (`None` if not graded), `status` (`graded` / `absent` / `annulled` / `other`) and `raw_grade` |
| `Summary` | The result of `summarize()`: every statistic plus the `iqr` and `pass_rate` properties |
| `Standing` | The result of `standing()`: rank, ties, percentile, rank within the discipline, z-score and neighbours |

---

## ⚙️ How it works

```mermaid
flowchart LR
    A[rez.pdf] -->|pypdf| B[raw text]
    B -->|line regex| C[Candidates<br/>graded · absent · annulled]
    C --> D[stats<br/>numpy]
    C --> E[plots<br/>matplotlib]
    D --> F[terminal tables]
    D --> G[CSV · JSON · Markdown]
    E --> G
```

- **Parsing.** Each line of text is matched against `<row> <ID> <discipline…> <grade-or-status>`. Grades must be between 0 and 10. A word in the grade column is classified as absent (`Absent`, `Absentă`, …), annulled (`Anulat`, `Eliminat`, …) or other. Lines that don't match, such as the title, the table header and page numbers, are skipped.
- **Ranking.** Ranking uses standard competition ranking ("1224"): candidates with equal grades share a rank, and the next rank skips accordingly. The **percentile** is the share of graded candidates with a strictly lower grade.
- **Most common grade.** Grades are counted in hundredths, with rounding. The original script used `int(grade * 100)`, which gets 150 of the 1474 grades wrong because of floating-point error. For example, `8.56 * 100` is `855.999…`.
- **Pass rate.** The pass rate is the share of graded candidates at or above `--pass-mark`. The default is 5.00, the usual minimum written-exam grade; change it if the rules differ.
- **Turnout.** Turnout is `(registered − absent) / registered`.

### Project layout

```text
ubb_admission/
├── models.py    Candidate, ExamResults, Metadata, Status, discipline matching
├── parser.py    PDF/CSV/JSON/TXT → ExamResults
├── stats.py     summaries, attendance, bands, ranking, cut-offs, comparison
├── plots.py     six chart types + dashboard
├── export.py    CSV, JSON and Markdown writers
└── cli.py       the `ubb-admission` command
tests/           pytest suite (parsing, stats, exports, CLI, real PDF)
docs/images/     charts used in this README
main.py          backwards-compatible entry point
rez.pdf          July 2024 results (source data)
```

---

## 📌 July 2024 at a glance

From the bundled `rez.pdf` (written exam, 19 July 2024):

- **1,494** candidates registered. **1,474** were graded, **19** were absent and **1** paper was annulled.
- The overall **mean was 7.27** and the **median 7.43**, with a long left tail (skewness −0.62).
- **94.5%** scored 5.00 or more.
- **Informatică** (1,032 graded) had a higher mean (7.34) and a tighter spread (σ 1.13).
- **Matematică** (442 graded) had a wider spread (σ 1.65). It had more candidates below 5, and also all three **perfect 10s**.
- The busiest band was **7.00–7.99**, with 28.7% of graded candidates.

Regenerate these numbers any time with `ubb-admission report`.

---

## 🧪 Development

```bash
pip install -e ".[dev]"
pytest -q
```

The suite covers parsing edge cases, the statistics, ranking with ties, CSV and JSON round-trips, every CLI command, and the real `rez.pdf`. CI runs it on Ubuntu and Windows.

**Using a different PDF?** Any results list whose rows look like `12 1015 Matematică 9.50` should parse. If yours doesn't, convert it to CSV with the columns `Nr. crt.,Legitimație,Disciplina,Nota` and use `-i results.csv`.

---

## ⚠️ Disclaimer

This is an unofficial project and is not affiliated with Babeș-Bolyai University. The bundled data is the publicly posted list of written-exam results for the **July 2024** BSc admission session at the Faculty of Mathematics and Computer Science. Candidates appear only by their anonymous registration number. The statistics describe the written exam only; they are **not** the final admission results. For decisions, always check the official announcements.

## 📄 License

[MIT](LICENSE)
