"""Run the tests of block 2.

    python tests/part_2/run.py                              everything
    python tests/part_2/run.py --set projects own           some sets
    python tests/part_2/run.py --only 73_mounted_apps       one or several projects, combinations...
    python tests/part_2/run.py --server hypercorn           on another server
    python tests/part_2/run.py --list                       the names

The exit code is 0 when all is right, 1 when a test is red, 2 when it cannot run.
"""
import argparse
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context

import call_projects
import check_the_checker
import combinations_set
import late_call_set
import own_projects
import server
import several_apps_set
import volume_set

SETS = {
    "checker": check_the_checker,
    "projects": call_projects,
    "own": own_projects,
    "combinations": combinations_set,
    "late": late_call_set,
    "apps": several_apps_set,
    "volume": volume_set,
}
SERVERS_AT_ONCE = 6  # at most


def run_one(set_name, name, kind):
    """Run in another process: (sent, problems, reason when skipped, seconds)."""
    started = time.monotonic()
    try:
        sent, problems, skipped = SETS[set_name].run(name, kind)
    except Exception:
        sent, problems, skipped = 0, ["THE TEST ITSELF FAILED:\n" + traceback.format_exc()], None
    return sent, problems, skipped, time.monotonic() - started


def chosen_work(options):
    work = [(s, name) for s in options.set for name in SETS[s].names() if not options.only or name in options.only]
    unknown = set(options.only or []) - {name for _, name in work}
    if unknown:
        sys.exit(f"unknown names: {', '.join(sorted(unknown))} (see --list)")
    return work


def print_result(set_name, name, result, shown):
    sent, problems, skipped, seconds = result
    state = "SKIP" if skipped else "FAIL" if problems else "ok"
    print(f"{state:5}{set_name}/{name}  {sent} requests, {seconds:.1f} s" + (f"  ({skipped})" if skipped else ""), flush=True)
    for problem in problems[:shown]:
        print("       " + problem)
    if len(problems) > shown:
        print(f"       ... and {len(problems) - shown} more")


def read_options():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", nargs="+", choices=SETS, default=list(SETS))
    parser.add_argument("--only", nargs="+", metavar="NAME")
    parser.add_argument("--server", choices=server.NEEDS, default="uvicorn")
    parser.add_argument("--show", type=int, default=12, help="failures printed for each project")
    parser.add_argument("--jobs", type=int, choices=range(1, SERVERS_AT_ONCE + 1), default=SERVERS_AT_ONCE, help="servers at once")
    parser.add_argument("--list", action="store_true")
    return parser.parse_args()


def main():
    options = read_options()
    work = chosen_work(options)
    if options.list:
        print("\n".join(f"{s}/{name}" for s, name in work))
        return 0
    missing = server.missing_modules(options.server)
    if missing:
        print(f"cannot run on {options.server}: not installed: {', '.join(missing)}", file=sys.stderr)
        return 2
    started, totals = time.monotonic(), {"ok": 0, "red": 0, "skipped": 0, "requests": 0}
    with ProcessPoolExecutor(options.jobs, mp_context=get_context("spawn")) as pool:
        # the longest sets first, so that the end is not one long test alone
        futures = {pool.submit(run_one, s, name, options.server): (s, name) for s, name in reversed(work)}
        for future in as_completed(futures):
            result = future.result()
            print_result(*futures[future], result, options.show)
            totals["requests"] += result[0]
            totals["skipped" if result[2] else "red" if result[1] else "ok"] += 1
    print(f"\n{totals['ok']} ok, {totals['red']} red, {totals['skipped']} skipped, {totals['requests']} requests, {time.monotonic() - started:.0f} s")
    return 1 if totals["red"] else 0


if __name__ == "__main__":
    sys.exit(main())
