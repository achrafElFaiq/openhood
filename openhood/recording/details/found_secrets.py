"""The secrets met during one request. `return api_key` gives a secret to a caller that has another name for it: once a value was held by
a secret name, it is hidden wherever it goes next."""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qsl

from .describe_value import name_in_path
from .hide_secrets import MASK, is_secret_name

MAX_SECRETS = 200                                                # of one request
_CUT = "… +"
_CUT_TEXT = re.compile(r"([^\n]+?)(['\"]?… \+[\d,]+ characters)")


class FoundSecrets:
    def __init__(self):
        self.values: set[str] = set()
        self.searched, self.search = 0, None                     # how many values the pattern looks for, the pattern

    def add(self, name, value) -> None:
        if is_secret_name(name):
            self.add_value(value)

    def add_value(self, value) -> None:
        """Only a text that can be recognised: the others would hide ordinary words."""
        if issubclass(type(value), str) and len(self.values) < MAX_SECRETS:
            text = str.__str__(value)
            if _can_be_recognised(text):
                self.values |= _ways_to_write(text)

    def add_exchange(self, request: dict, answer: dict) -> None:
        """Those of the request itself: the function that reads them may be a library's, whose values are not followed."""
        for name, value in request["headers"]:
            if name == "cookie":
                for cookie in value.split(";"):                  # `session=abc`: the app reads abc
                    self.add_value(cookie.partition("=")[2].strip().strip('"'))
            else:                                                # "Bearer abc": the app reads abc
                self.add(name, value.split(" ", 1)[-1] if name == "authorization" else value)
        fields = [*parse_qsl(request["query"]), *(request.get("params") or {}).items()]
        if "x-www-form-urlencoded" in request["type"]:
            fields += parse_qsl(request["body"].decode("utf-8", "replace"))
        for name, value in fields:
            self.add(name, value)
        for message in (request, answer):
            if "json" in message["type"] or not message["type"]:
                try:
                    self._add_json(json.loads(message["body"]))
                except (ValueError, RecursionError):
                    pass

    def _add_json(self, data) -> None:
        if isinstance(data, dict):
            for name, value in data.items():
                self.add(name, value)
                self._add_json(value)
        elif isinstance(data, list):
            for value in data:
                self._add_json(value)

    # -------------------------------------------------------------- hiding them
    def mask(self, text: str) -> str:
        if not self.values:
            return text
        if self._any_of_them().search(text):
            for value in sorted(self.values, key=len, reverse=True):
                text = text.replace(value, MASK)
        return _CUT_TEXT.sub(lambda cut: self._mask_the_end(cut[1]) + cut[2], text) if _CUT in text else text

    def as_json(self, data) -> str:
        """JSON data as text, masked. Most of the time it holds no secret, and its values are not looked at one by one."""
        text = json.dumps(data, ensure_ascii=False)
        may_hold_one = self.values and (_CUT in text or self._any_of_them().search(text))
        return json.dumps(self.mask_data(data), ensure_ascii=False) if may_hold_one else text

    def _any_of_them(self) -> re.Pattern:
        """Any secret, as it is or as JSON writes it."""
        if self.searched != len(self.values):
            in_json = {json.dumps(value, ensure_ascii=False)[1:-1] for value in self.values}
            self.searched, self.search = len(self.values), re.compile("|".join(map(re.escape, self.values | in_json)))
        return self.search

    def mask_data(self, data):
        if isinstance(data, dict):
            return {self.mask_data(name): self.mask_data(value) for name, value in data.items()}
        if isinstance(data, (list, tuple)):
            return [self.mask_data(value) for value in data]
        return self.mask(data) if isinstance(data, str) else data

    def _mask_the_end(self, text: str) -> str:
        """A long text was cut: its end may be the beginning of a secret."""
        for value in self.values:
            place = text.find(value[:4], max(0, len(text) - len(value)))
            while place >= 0:
                if value.startswith(text[place:]):
                    return text[:place] + MASK
                place = text.find(value[:4], place + 1)
        return text


def _can_be_recognised(text: str) -> bool:
    """A number, or a short or plain word, would hide ordinary text."""
    is_a_number = not re.search(r"[^\d.,+\s-]", text)
    has_a_digit, has_a_space = re.search(r"\d", text), re.search(r"\s", text)
    return not is_a_number and (len(text) >= 16 or len(text) >= 8 and bool(has_a_digit) and not has_a_space)


def _ways_to_write(text: str) -> set[str]:
    """As it is, inside JSON, inside the text of a Python value, and in the path of a field (describe_value.py)."""
    inside_both_quotes = repr(text + "'\"")[1:-4]
    return {text, json.dumps(text)[1:-1], json.dumps(text, ensure_ascii=False)[1:-1], repr(text)[1:-1], inside_both_quotes,
            name_in_path(text)}
