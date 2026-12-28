"""Runs the tests: python run.py [--set NAME] [--only TEXT] [--list]"""
import argparse
import signal
import sys
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]  # ports.py is beside this folder
sys.dont_write_bytecode = True

import framework  # noqa: E402
import server  # noqa: E402

SLOTS = 5  # servers at the same time
SETS = sorted(path.stem for path in HERE.glob("test_*.py"))


def run(test):
    """(kind, reasons): green, red, skip, or cannot when the test itself has a problem."""
    bench = framework.Bench()
    try:
        test.run(bench)
        return "green", []
    except framework.Red as red:
        return "red", red.problems
    except AssertionError as red:
        return "red", [str(red)]
    except framework.Skip as skip:
        return "skip", [str(skip)]
    except Exception:
        return "cannot", traceback.format_exc().splitlines()[-8:]
    finally:
        bench.close()


def run_all(tests, show):
    """Runs several tests at once, never with more servers than SLOTS."""
    results, free, changed = [], SLOTS, threading.Condition()
    waiting = sorted(tests, key=lambda test: (not test.slow, -test.servers))

    def next_test():
        nonlocal free
        with changed:
            while waiting:
                if fits := next((test for test in waiting if test.servers <= free), None):
                    waiting.remove(fits)
                    free -= fits.servers
                    return fits
                changed.wait()

    def work():
        nonlocal free
        while test := next_test():
            begin = time.monotonic()
            kind, reasons = run(test)
            show(test, kind, reasons, time.monotonic() - begin)
            with changed:
                results.append(kind)
                free += test.servers
                changed.notify_all()

    threads = [threading.Thread(target=work, daemon=True) for _ in range(SLOTS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def show(test, kind, reasons, seconds):
    if kind != "green":
        lines = [f"    {reason[:400]}" for reason in reasons[:6]] + [f"    ... and {len(reasons) - 6} more"] * (len(reasons) > 6)
        print("\n".join([f"{kind.upper():<6}  {test.set}/{test.name}", *lines]), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=[name.removeprefix("test_") for name in SETS])
    parser.add_argument("--only", default="", metavar="TEXT", help="tests whose set/name contains TEXT")
    parser.add_argument("--loop", choices=("asyncio", "uvloop"), default="asyncio", help="the event loop of uvicorn")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--times", action="store_true", help="also say how long each test took")
    options = parser.parse_args()
    server.Server.loop = options.loop
    begin = time.monotonic()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(2))
    for name in SETS:
        __import__(name)
    tests = [test for test in framework.TESTS if options.set in (None, test.set) and options.only in f"{test.set}/{test.name}"]
    if options.list:
        print("\n".join(f"{test.set}/{test.name}" for test in tests))
        return 0

    def show_with_time(test, kind, reasons, seconds):
        if options.times:
            print(f"{seconds:6.1f} s  {kind:<6}  {test.set}/{test.name}", flush=True)
        show(test, kind, reasons, seconds)

    try:
        results = run_all(tests, show_with_time)
    finally:  # also after Ctrl+C or SIGTERM
        with server.STARTING:
            server.INTERRUPTED.set()
        for bench in list(framework.OPEN):
            bench.close()
        for prepared in framework.PREPARED:
            prepared.close()
    print(f"{len(tests)} tests, {results.count('red')} red, {time.monotonic() - begin:.0f} s")
    return 2 if "cannot" in results or not tests else 1 if "red" in results else 0


if __name__ == "__main__":
    sys.exit(main())
