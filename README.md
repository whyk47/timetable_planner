# timetable-planner

Find clash-free NTU timetables from your own STARS planner data, ranked by free days, short streaks and late starts.

[![CI](https://github.com/whyk47/timetable_planner/actions/workflows/ci.yml/badge.svg)](https://github.com/whyk47/timetable_planner/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-green.svg)](LICENSE)

Picking class indexes in NTU STARS means checking many combinations by hand. This tool reads the
planner and course pages that you saved, searches the index combinations, drops every clash, and
shows the best timetables in a small Tkinter window (or as text).

### Planned timetables

The best result for the sample courses (SC2001, AB1201, AD1102), then the runner-up, in the Tkinter window. Each course has one colour. Arrow keys move between ranks.

![Rank 1 timetable: five free days, four-day streak](docs/images/timetable-rank1.png)

![Rank 2 timetable: four free days](docs/images/timetable-rank2.png)

## How it works

```mermaid
flowchart LR
    A[STARS login<br/>stars_downloader.py<br/>Selenium] -->|planner + course HTML| B[data/]
    S[samples/<br/>public course pages] -.-> B
    B --> C[extract.py<br/>BeautifulSoup]
    C -->|Course, Index, Lesson| D[models.py]
    D --> E[pruning_grid.py<br/>slot grid + clash sets]
    E --> F[parallel_planner.py<br/>one process per course combination<br/>MRV search with pruning]
    F --> G[solution_heap.py<br/>score and keep top results]
    G --> H[ui.py Tkinter<br/>or text output]
```

1. `StarsDownloader` logs in with Selenium, adds missing courses to your planner, and saves each
   course page plus the planner page (`stars.html`, which holds the live vacancy counts).
2. `Parser` turns the HTML into `Course` / `Index` / `Lesson` models. Indexes with identical
   schedules are merged (for example `00161/00163`).
3. `PruningGrid` maps every (day, hour) slot to the indexes that occupy it. Choosing an index
   prunes every index that clashes with it.
4. `Planner` runs one search per combination of courses in a `ProcessPoolExecutor`. Each search
   picks the course with the fewest remaining indexes first (MRV) and backtracks.
5. `SolutionHeap` scores each timetable and keeps the best 50, without duplicates. The score
   compares, in order: fewest indexes without vacancy, most free days, longest run of free days,
   fewest early tutorial, lab and seminar lessons, then total AUs.

## Quickstart

```bash
git clone https://github.com/whyk47/timetable_planner
cd timetable_planner
pip install -e ".[dev]"        # tested on Python 3.12 and 3.14
pytest                          # 19 tests, no network, browser or display

# Search the bundled sample pages, print the top five results
timetable-ui SC2001 AB1201 AD1102 -n 3 --data-dir samples --no-gui
# Drop --no-gui to open the Tkinter window (not tested in this repo's CI)
```

Download your own data (untested here: needs network, Chrome and a STARS account):

```bash
cp .env.example .env            # then fill in stars_id and stars_password
timetable-download SC2001 AB1201 AD1102 --headless   # writes to data/
timetable-ui SC2001 AB1201 AD1102 -n 3 --assigned SC2001=10254
```

### Example output

Produced by running the `timetable-ui` command above on the sample pages:

```text
#1 score=(0, 5, 4, 0, 9) {'SC2001': '10253', 'AD1102': '00103', 'AB1201': '00168/00178'}
#2 score=(0, 4, 4, 0, 9) {'SC2001': '10253', 'AD1102': '00103', 'AB1201': '00166/00175'}
#3 score=(0, 4, 4, -2, 9) {'SC2001': '10253', 'AD1102': '00103', 'AB1201': '00164/00165/00181'}
#4 score=(0, 4, 3, -2, 9) {'SC2001': '10253', 'AD1102': '00103', 'AB1201': '00162/00169/00179'}
#5 score=(0, 4, 3, -2, 9) {'SC2001': '10257', 'AD1102': '00103', 'AB1201': '00168/00178'}
```

The score tuple is `(-indexes without vacancy, free days, longest run of free days, -early-lesson
load, total AUs)`. Higher is better. Free days count Mon-Sun, so a Mon-Sat week with one busy day
shows 6.

## Configuration

| Name | Where | Default | Meaning |
|---|---|---|---|
| `stars_id` | env var or `.env` | none (required) | STARS username |
| `stars_password` | env var or `.env` | none (required) | STARS password |
| `--data-dir` | both commands | `data` | Folder for saved HTML (git-ignored) |
| `--headless` | `timetable-download` | off | Run Chrome without a window |
| `-n`, `--num` | `timetable-ui` | required | How many of the listed courses to take |
| `--assigned COURSE=INDEX` | `timetable-ui` | none | Index you already hold; its vacancy counts as one more |
| `--no-gui` | `timetable-ui` | off | Print the top five instead of opening Tkinter |

## Related projects

A web search found other open-source NTU timetable tools, for example
[koallen/ntu-course-planner-cli](https://github.com/koallen/ntu-course-planner-cli),
[kenrick95/plan](https://github.com/kenrick95/plan),
[dqbd/ntu-stars-ical](https://github.com/dqbd/ntu-stars-ical) and
[btzy/autotimetable](https://github.com/btzy/autotimetable) (NUS). I did not review them in depth.
By their descriptions they plan from course data or export a timetable to iCal. This project
instead reads your own STARS planner (including vacancies), searches index combinations in
parallel and ranks the clash-free results. Check those projects too before you rely on this one.

## Limitations

- The parser depends on the current STARS HTML layout. If NTU changes it, parsing breaks.
- Use your own account only. The tool reads only pages that you can already see.
- Lessons on days or hours outside Mon-Sat 08:30-18:30 are not handled (a Sunday lesson raises an error).
- Lesson types `Tut`, `Lab` and `Sem` count as "physical"; everything else counts as online or optional.
- The search is exhaustive over index combinations, so many courses with many indexes get slow.
- The Selenium download flow and the Tkinter window have no automated tests.
- Not affiliated with, or endorsed by, Nanyang Technological University.

## Ethics and terms

STARS is an NTU system. Automating a login may be restricted by NTU's IT usage policy, so read it
first. Use this tool only with your own account, at a low rate (the downloader waits between
actions), and never share your credentials, your `.env` or the files in `data/`. They contain
personal registration data. This project is for personal planning. It does not try to bypass
queues, vacancy limits or any other control, and it does not register courses for you.

## Project structure

```text
src/timetable_planner/
  models.py            Lesson, Index, Course, Solution (pydantic)
  extract.py           HTML to models (BeautifulSoup)
  pruning_grid.py      slot grid and clash pruning
  solution_heap.py     scoring and top-N heap
  parallel_planner.py  parallel backtracking search
  stars_downloader.py  Selenium download (network, Chrome)
  ui.py                Tkinter viewer
  cli.py               timetable-ui and timetable-download
samples/               public course pages and a sanitised planner page
tests/                 headless pytest suite
```

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[MIT](LICENSE). Copyright (c) 2026 Yen Kit Chow.
