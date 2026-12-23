import csv
import io
import json


def _header(entries: list[dict]) -> list[str]:
    return sorted({key for entry in entries for key in entry})


def to_csv(entries: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=_header(entries))
    writer.writeheader()
    writer.writerows(entries)
    return out.getvalue()


def to_json(entries: list[dict]) -> str:
    return json.dumps(entries)


def to_xml(entries: list[dict]) -> str:
    return "<entries>" + "".join(f"<entry amount='{entry['amount']}'/>" for entry in entries) + "</entries>"


FORMATS = {
    "csv": ("text/csv", to_csv),
    "json": ("application/json", to_json),
}
