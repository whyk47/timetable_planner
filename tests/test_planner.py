"""Headless tests: no network, no browser, no display. Uses the HTML in samples/."""

from pathlib import Path

import pytest

from timetable_planner.extract import Parser
from timetable_planner.models import Course, Index, Lesson, Solution
from timetable_planner.parallel_planner import Planner
from timetable_planner.pruning_grid import PruningGrid
from timetable_planner.solution_heap import SolutionHeap

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
COURSES = ["SC2001", "AB1201", "AD1102"]


@pytest.fixture(scope="module")
def parsed() -> Parser:
    parser = Parser(str(SAMPLES))
    parser.process_all_courses(COURSES)
    return parser


def lesson(kind="Lec", day=1, start=9, duration=1) -> Lesson:
    return Lesson(lesson_type=kind, day=day, start=start, duration=duration)


def make_course(code: str, aus: int = 3, **indexes: list[Lesson]) -> Course:
    return Course(
        name=code,
        code=code,
        aus=aus,
        indexes={i: Index(index=i, vacancies=5, lessons=ls) for i, ls in indexes.items()},
    )


def clashes(assignment: dict[str, str], courses: dict[str, Course]) -> bool:
    seen: set[tuple[int, int]] = set()
    for code, idx in assignment.items():
        for les in courses[code].get_index(idx).lessons:
            for period in les.periods:
                if period in seen:
                    return True
                seen.add(period)
    return False


# --- parsing -------------------------------------------------------------


def test_parse_course_metadata(parsed):
    course = parsed.courses["SC2001"]
    assert course.code == "SC2001"
    assert course.name == "ALGORITHM DESIGN & ANALYSIS"
    assert course.aus == 3
    assert len(course.indexes) == 6


def test_parse_lessons(parsed):
    index = parsed.courses["SC2001"].get_index("10253")
    got = {(x.lesson_type, x.day, x.start, x.duration) for x in index.lessons}
    assert got == {
        ("Lec/Studio", 2, 12, 1),
        ("Lec/Studio", 4, 14, 1),
        ("Tut", 1, 12, 1),
        ("Lab", 3, 10, 2),
    }


def test_identical_indexes_are_merged(parsed):
    course = parsed.courses["AB1201"]
    assert "00161/00163" in course.indexes
    assert course.get_index("00163") is course.get_index("00161")
    assert course.get_index_key("00161") == "00161/00163"


def test_vacancies_come_from_stars_page(parsed):
    assert "SC2001" in parsed.vacancies
    assert all(v >= 0 for v in parsed.vacancies["SC2001"].values())
    assert parsed.get_vacancies("SC2001", "99999") == 0  # known course, unknown index
    assert parsed.get_vacancies("ZZ9999", "00000") == 10  # course not on the planner page


def test_missing_data_folder_returns_empty(tmp_path, capsys):
    parser = Parser(str(tmp_path / "nope"))
    assert parser.process_all_courses() == {}
    assert "not found" in capsys.readouterr().out


# --- models --------------------------------------------------------------


def test_lesson_periods_and_end():
    les = lesson(day=2, start=10, duration=3)
    assert les.end == 13
    assert les.periods == [(2, 10), (2, 11), (2, 12)]


def test_lesson_periods_clip_after_last_slot():
    assert lesson(start=18, duration=3).periods == [(1, 18)]


def test_index_merge_adds_vacancies():
    a, b = Index(index="1", vacancies=2), Index(index="2", vacancies=3)
    a.merge(b)
    assert (a.index, a.vacancies, a.vacant) == ("1/2", 5, True)


def test_physical_lesson_detection():
    idx = Index(index="1", lessons=[lesson("Lec", day=1), lesson("Tut", day=2)])
    assert not idx.has_physical_lesson(1)
    assert idx.has_physical_lesson(2)


# --- pruning grid --------------------------------------------------------


def test_grid_slot_and_bounds(parsed):
    grid = PruningGrid.construct(parsed.courses)
    assert ("SC2001", "10253") in grid.slot(1, 12)  # Monday 12:30 tutorial
    with pytest.raises(ValueError):
        grid.slot(7, 8)
    with pytest.raises(ValueError):
        grid.slot(1, 7)


def test_clashing_indexes_includes_itself(parsed):
    grid = PruningGrid.construct(parsed.courses)
    index = parsed.courses["SC2001"].get_index("10253")
    assert "10253" in grid.clashing_indexes(index)["SC2001"]


def test_prune_day_flags_only_physical_lessons():
    courses = {
        "AA0001": make_course("AA0001", i1=[lesson("Lec", day=1, start=9)]),
        "BB0001": make_course("BB0001", i2=[lesson("Tut", day=1, start=9)]),
    }
    pruned = PruningGrid.construct(courses).prune_day(1)
    assert dict(pruned) == {"BB0001": {"i2"}}


def test_pruned_set_add_and_remove_are_inverse():
    pruned = {"A": {"1"}}
    new = PruningGrid.get_new_pruned({"A": {"1", "2"}}, pruned)
    assert new == {"A": {"2"}}
    PruningGrid.add_new_pruned(new, pruned)
    assert pruned == {"A": {"1", "2"}}
    PruningGrid.remove_new_pruned(new, pruned)
    assert pruned == {"A": {"1"}}


# --- solution heap -------------------------------------------------------


def test_solution_score_counts_free_days_and_mornings():
    courses = {
        "AA0001": make_course("AA0001", a=[lesson("Tut", day=1, start=8)]),
        "BB0001": make_course("BB0001", aus=4, b=[lesson("Lab", day=3, start=9)]),
    }
    sol = SolutionHeap(courses, {}).get_solution({"AA0001": "a", "BB0001": "b"})
    # (-no-vacancy, free days, longest streak, -morning load, AUs)
    assert sol.score == (0, 5, 4, -3, 7)


def test_vacancy_shortfall_is_flagged():
    course = make_course("AA0001", a=[lesson("Tut")])
    course.indexes["a"].vacancies = 0
    sol = SolutionHeap({"AA0001": course}, {}).get_solution({"AA0001": "a"})
    assert sol.vacancy_shortfall == {("AA0001", "a")}
    assert sol.score[0] == -1


def test_heap_keeps_best_and_ignores_duplicates():
    heap = SolutionHeap({}, {}, limit=2)
    for n in (1, 3, 2, 3):
        heap.add_solution(Solution(assignment={"X": str(n)}, vacancy_shortfall=set(), score=(n,)))
    assert [s.score for s in heap.get_sorted_results()] == [(3,), (2,)]


# --- planner -------------------------------------------------------------


def test_worker_task_finds_clash_free_best(parsed):
    planner = Planner(parsed.courses, target_num=3)
    results = planner.worker_task(set(COURSES), limit=50)
    assert results
    assert all(not clashes(r.assignment, parsed.courses) for r in results)
    assert results[0].assignment == {
        "SC2001": "10253",
        "AD1102": "00103",
        "AB1201": "00168/00178",
    }
    assert results[0].score == (0, 5, 4, 0, 9)


def test_run_planner_parallel_matches_single_process(parsed):
    results = Planner(parsed.courses, target_num=3).run_planner()
    assert len(results) == len({frozenset(r.assignment.items()) for r in results})
    assert all(not clashes(r.assignment, parsed.courses) for r in results)
    assert results[0].assignment == {
        "SC2001": "10253",
        "AD1102": "00103",
        "AB1201": "00168/00178",
    }


def test_planner_picks_subset_of_courses(parsed):
    results = Planner(parsed.courses, target_num=2).run_planner()
    assert results
    assert all(len(r.assignment) == 2 for r in results)
    assert all(not clashes(r.assignment, parsed.courses) for r in results)
