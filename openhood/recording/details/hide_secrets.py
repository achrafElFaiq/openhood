"""What must not be shown: known by the name that holds it (api_key), or by its form (Bearer abc...)."""

from __future__ import annotations

import functools
import re

MASK = "•••"
_SECRET_NAMES = re.compile(
    r"password|passwd|pwd|passphrase|secret(?!ar)|credential|apikey|authorization|cookie"
    r"|(private|access|stripe|signing|encryption)key|signature|jwt|ssn$|cardnumber|^cvv|^cvc|^dsn$|databaseurl|connectionstring"
    r"|sessionid|(^|[a-z])token$|^otp$|^pin$")
_SECRET_FORMS = [(re.compile(form, re.S), shown) for form, shown in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", MASK),
    (r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*", MASK),                                                        # JWT
    (r"(?i)\b(bearer|basic)\s+[\w.~+/=-]{8,}", rf"\1 {MASK}"),
    (r"(?i)\b([a-z][a-z0-9+.-]*://[^\s:/@'\"]*):[^\s/@'\"]+@", rf"\1:{MASK}@"),                           # user:password@host
    (r"\b(sk|pk|rk)[-_][\w-]{12,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bAKIA[0-9A-Z]{16}\b"
     r"|\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}", MASK),                                                  # keys of known services
    (r"(?i)\b((?:[a-z]+[_-])*(?:password|passwd|pwd|secret|api[_-]?key|token|signature|sig|x-amz-[a-z-]+)['\"]?\s*[=:]\s*['\"]?)"
     r"[^\s'\"&,;}•)]+", rf"\1{MASK}"))]                                                                 # password=...


@functools.lru_cache(10_000)
def _is_secret(name: str) -> bool:
    return bool(_SECRET_NAMES.search(re.sub(r"[^a-z0-9]", "", name.lower())))


def is_secret_name(name) -> bool:
    """api_key, X-Api-Key, stripeKey."""
    return issubclass(type(name), str) and _is_secret(str.__str__(name))


def is_blank(value) -> bool:
    """Nothing to hide. A value of the project is never asked: its answer would be a function of the project."""
    return value is None or type(value) in (str, bytes, bytearray) and not value


def hide(text: str) -> str:
    """The text without the secrets that have a known form. A secret written as plain words cannot be recognised."""
    for form, shown in _SECRET_FORMS:
        text = form.sub(shown, text)
    return text


def hide_data(data):
    """JSON data without its secrets."""
    if isinstance(data, dict):
        return {name: MASK if is_secret_name(name) and value not in (None, "") else hide_data(value) for name, value in data.items()}
    if isinstance(data, list):
        return [hide_data(value) for value in data]
    return hide(data) if isinstance(data, str) else data
