"""Console entry points: ``timetable-download`` and ``timetable-ui``."""

import argparse
import sys

DEFAULT_DATA_DIR = "data"


def _parse_assigned(items: list[str]) -> dict[str, str]:
    assigned = {}
    for item in items:
        code, sep, index = item.partition("=")
        if not sep or not code or not index:
            raise SystemExit(f"Bad --assigned value {item!r}; use COURSE=INDEX.")
        assigned[code] = index
    return assigned


def download(argv: list[str] | None = None) -> int:
    """Download STARS planner pages for the given courses (needs network and Chrome)."""
    ap = argparse.ArgumentParser(
        prog="timetable-download",
        description="Download your STARS planner page and course pages.",
    )
    ap.add_argument("courses", nargs="+", help="course codes, e.g. SC2001 AB1201")
    ap.add_argument("--data-dir", default=DEFAULT_DATA_DIR)
    ap.add_argument("--headless", action="store_true")
    args = ap.parse_args(argv)

    from .stars_downloader import StarsDownloader

    downloader = StarsDownloader(headless=args.headless, data_dir=args.data_dir)
    try:
        if not downloader.login():
            return 1
        downloader.scrape_modules(args.courses)
    finally:
        downloader.quit()
    return 0


def ui(argv: list[str] | None = None) -> int:
    """Search for timetables in a data folder and show them in a Tk window."""
    ap = argparse.ArgumentParser(
        prog="timetable-ui",
        description="Search clash-free timetables and browse them in a Tkinter window.",
    )
    ap.add_argument("courses", nargs="+", help="candidate course codes")
    ap.add_argument("-n", "--num", type=int, required=True, help="number of courses to pick")
    ap.add_argument("--data-dir", default=DEFAULT_DATA_DIR)
    ap.add_argument(
        "--assigned",
        nargs="*",
        default=[],
        metavar="COURSE=INDEX",
        help="indexes you already hold",
    )
    ap.add_argument("--no-gui", action="store_true", help="print the top results instead")
    args = ap.parse_args(argv)

    from .extract import Parser
    from .parallel_planner import Planner

    parser = Parser(args.data_dir)
    parser.process_all_courses(args.courses)
    planner = Planner(
        parser.courses,
        target_num=args.num,
        assigned_indexes=_parse_assigned(args.assigned),
    )
    solutions = planner.run_planner()
    if not solutions:
        print("No solutions found.")
        return 1
    if args.no_gui:
        for rank, sol in enumerate(solutions[:5], 1):
            print(f"#{rank} score={sol.score} {sol.assignment}")
        return 0
    from .ui import TimetableGUI

    TimetableGUI(solutions, parser.courses)
    return 0


if __name__ == "__main__":
    sys.exit(ui())
