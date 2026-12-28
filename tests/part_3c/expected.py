"""What the page must show, worked out from the spec and from what the test sent."""
import re
import time
from datetime import datetime, timedelta, timezone

DURATION = re.compile(r"<0\.1 ms|\d\.\d ms|[1-9]\d+ ms|\d\.\d\d s|[1-9]\d+\.\d s")


def seconds_shown(text):
    """The shortest and the longest time that are written like this text: '1.25 s' is 1.245 to 1.255."""
    assert DURATION.fullmatch(text), f"{text!r} is not written as a duration of the spec"
    if text.startswith("<"):
        return 0, 0.0001
    number, unit = text.split()
    scale = 0.001 if unit == "ms" else 1
    decimals = len(number.partition(".")[2])
    half_a_digit = 0.5 * 10**-decimals
    return (float(number) - half_a_digit) * scale, (float(number) + half_a_digit) * scale


def check_duration(text, at_least, at_most):
    """The run lasted at least what its route waits, and at most the time since the request was sent."""
    shortest, longest = seconds_shown(text)
    assert longest >= at_least and shortest <= at_most, f"{text} is not between {at_least} s and {at_most} s"


def ago(seconds):
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)} h ago"
    return f"{int(seconds // 86400)} d ago"


def possible_agos(page, answer):
    """What `ago` can say now for a run that started between `sent` and `received`."""
    now = page.evaluate("Date.now()") / 1000
    shortest, longest = int(now - answer.received), int(now - answer.sent) + 1
    return {ago(seconds) for seconds in range(max(shortest, 0), longest + 1)}


# The browser is put in a time zone where it is about noon, so that no test meets midnight.
# It is never the zone of the machine, so that a time in the zone of the machine is seen as wrong.

def hours_at_noon():
    hours = 12 - datetime.now(timezone.utc).hour
    of_the_machine = -(time.altzone if time.localtime().tm_isdst else time.timezone) / 3600
    return hours + 1 if hours == of_the_machine else hours


HOURS = hours_at_noon()
TIME_ZONE = "Etc/GMT" if HOURS == 0 else f"Etc/GMT{-HOURS:+d}"  # its sign is the other way round


def clock_times(answer):
    """The times HH:MM:SS that a run can have in the browser."""
    return clock_times_between(answer.sent, answer.received)


def clock_times_between(first, last):
    zone = timezone(timedelta(hours=HOURS))
    return {datetime.fromtimestamp(second, zone).strftime("%H:%M:%S") for second in range(int(first), int(last) + 1)}
