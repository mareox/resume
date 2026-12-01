#!/usr/bin/env python3
"""Check that the Experience timeline in index.html matches resume.json.

resume.json is the single source of truth for the public resume. The PDFs are
generated from it in CI, but index.html keeps a hand-written copy of the
experience timeline. This script fails when the two disagree.

For each role, in order, it compares:
  - position:   <h3 class="timeline-role"> must equal work[i].position
  - company:    <p class="timeline-company"> must equal work[i].company, or
                start with it followed by ", " (for example
                "Palo Alto Networks, Embedded at Fortune 500 Clients")
  - date range: <div class="timeline-date"> must equal
                "{work[i].startDate} to {work[i].endDate}", the same format
                generate_pdf.py prints
  - location:   <p class="timeline-location"> must be a prefix of
                work[i].location (the JSON may add detail in parentheses)
It also checks that both files list the same number of roles.

Highlights are not compared: the website intentionally uses shorter bullets.

Standard library only. Usage:
    python3 scripts/check_experience_sync.py [--html index.html] [--json resume.json]
Exit code 0 when everything matches, 1 on any mismatch, 2 on a parse problem.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FIELD_CLASSES = {
    "timeline-date": "dates",
    "timeline-role": "position",
    "timeline-company": "company",
    "timeline-location": "location",
}


def normalize(text: str) -> str:
    """Collapse whitespace and unescape entities so formatting does not matter."""
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


class TimelineParser(HTMLParser):
    """Collect the text fields of each .timeline-item inside section#experience."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[dict[str, str]] = []
        self._stack: list[tuple[str, set[str], str | None]] = []
        self._in_experience_depth: int | None = None
        self._item_depth: int | None = None
        self._field: str | None = None
        self._field_depth: int | None = None
        self._buffer: list[str] = []

    VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr", "area", "col"}

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        attr = dict(attrs)
        classes = set((attr.get("class") or "").split())
        self._stack.append((tag, classes, attr.get("id")))
        depth = len(self._stack)

        if tag == "section" and attr.get("id") == "experience":
            self._in_experience_depth = depth
            return
        if self._in_experience_depth is None:
            return
        if "timeline-item" in classes and self._item_depth is None:
            self._item_depth = depth
            self.items.append({})
            return
        if self._item_depth is not None and self._field is None:
            for cls, field in FIELD_CLASSES.items():
                if cls in classes:
                    self._field = field
                    self._field_depth = depth
                    self._buffer = []
                    break

    def handle_endtag(self, tag):
        if tag in self.VOID or not self._stack:
            return
        # Pop up to and including the matching tag (tolerates sloppy nesting).
        while self._stack:
            depth = len(self._stack)
            open_tag, _, _ = self._stack.pop()
            if self._field is not None and depth == self._field_depth:
                field = self._field
                item = self.items[-1]
                if field in item:
                    raise ValueError(f"role {len(self.items)} has more than one '{field}' element")
                item[field] = normalize("".join(self._buffer))
                self._field = None
                self._field_depth = None
            if self._item_depth is not None and depth == self._item_depth:
                self._item_depth = None
            if self._in_experience_depth is not None and depth == self._in_experience_depth:
                self._in_experience_depth = None
            if open_tag == tag:
                break

    def handle_data(self, data):
        if self._field is not None:
            self._buffer.append(data)


def parse_html_roles(html_text: str) -> list[dict[str, str]]:
    parser = TimelineParser()
    parser.feed(html_text)
    parser.close()
    return parser.items


def check(html_path: Path, json_path: Path) -> list[str]:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    work = data.get("work")
    if not isinstance(work, list) or not work:
        raise ValueError(f"{json_path.name} has no 'work' entries")

    roles = parse_html_roles(html_path.read_text(encoding="utf-8"))
    if not roles:
        raise ValueError(
            f"no .timeline-item entries found inside section#experience in {html_path.name}"
        )

    errors: list[str] = []
    if len(roles) != len(work):
        errors.append(
            f"role count differs: {html_path.name} has {len(roles)}, "
            f"{json_path.name} has {len(work)}"
        )

    for i, (role, job) in enumerate(zip(roles, work), start=1):
        label = f"role {i} ({normalize(job.get('position', '?'))})"
        want_position = normalize(job.get("position", ""))
        want_company = normalize(job.get("company", ""))
        want_dates = normalize(f"{job.get('startDate', '')} to {job.get('endDate', '')}")
        want_location = normalize(job.get("location", ""))

        for field in ("position", "company", "dates", "location"):
            if field not in role:
                errors.append(f"{label}: {html_path.name} is missing the {field} element")

        got_position = role.get("position")
        if got_position is not None and got_position != want_position:
            errors.append(
                f"{label}: position differs\n"
                f"    {json_path.name}: {want_position!r}\n"
                f"    {html_path.name}: {got_position!r}"
            )

        got_company = role.get("company")
        if got_company is not None and not (
            got_company == want_company or got_company.startswith(want_company + ", ")
        ):
            errors.append(
                f"{label}: company differs\n"
                f"    {json_path.name}: {want_company!r}\n"
                f"    {html_path.name}: {got_company!r} "
                f"(must equal it or start with it followed by ', ')"
            )

        got_dates = role.get("dates")
        if got_dates is not None and got_dates != want_dates:
            errors.append(
                f"{label}: date range differs\n"
                f"    {json_path.name}: {want_dates!r} (startDate to endDate)\n"
                f"    {html_path.name}: {got_dates!r}"
            )

        got_location = role.get("location")
        if got_location is not None and not want_location.startswith(got_location):
            errors.append(
                f"{label}: location differs\n"
                f"    {json_path.name}: {want_location!r}\n"
                f"    {html_path.name}: {got_location!r} (must be a prefix of the JSON value)"
            )

    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--html", type=Path, default=REPO_ROOT / "index.html")
    ap.add_argument("--json", type=Path, default=REPO_ROOT / "resume.json")
    args = ap.parse_args(argv)

    try:
        errors = check(args.html, args.json)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if errors:
        print(
            f"Experience mismatch between {args.json.name} (source of truth) "
            f"and {args.html.name}:",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        print(
            f"Fix: edit {args.json.name} first, then mirror the change into the "
            f"Experience timeline in {args.html.name}.",
            file=sys.stderr,
        )
        return 1

    print(f"OK: {args.html.name} experience timeline matches {args.json.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
