"""Positional parser for a school lunch-menu calendar PDF.

Pure stdlib + pdfplumber; no Home Assistant imports, so it can be tested
standalone. The PDF is a one-page Canva calendar: weekday headers across
the top, a date number in each cell, then menu lines (entree first, sides,
then an "Alt:" line). Words are assigned to cells by coordinates.
"""

from __future__ import annotations

import calendar
import io
import re
from collections import defaultdict
from datetime import date

import pdfplumber

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday")
# Some menus misspell a weekday header; tolerate near misses.
_WEEKDAY_ALIASES = {"wednesay": "wednesday", "tuesay": "tuesday", "thursay": "thursday"}
_MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
# A second entree line ending in one of these is mid-phrase, so the third
# line is still part of the entree ("Hamburger or / Cheeseburger on Whole /
# Grain Bun", "Cheesy Chicken / Enchilada Soup with / Tortilla Chips").
_DANGLING = {"or", "with", "w/", "&", "on", "whole", "ripper"}


def find_menu_pdf(html: str, base_url: str, keywords: str = "elementary lunch") -> str | None:
    """Return the menu PDF URL whose filename contains all keywords."""
    from urllib.parse import urljoin

    hrefs = re.findall(r'href="([^"]+\.pdf[^"]*)"', html, flags=re.IGNORECASE)
    wanted = [w for w in re.split(r"[\s,]+", keywords.lower()) if w]
    for href in hrefs:
        name = href.rsplit("/", 1)[-1].lower()
        if all(w in name for w in wanted):
            return urljoin(base_url, href)
    # Fallback: any lunch PDF that is not breakfast/middle/high school.
    for href in hrefs:
        name = href.rsplit("/", 1)[-1].lower()
        if "lunch" in name and not any(
            skip in name for skip in ("breakfast", "_ms_", "middle", "high")
        ):
            return urljoin(base_url, href)
    return None


def _clean_line(words: list[str]) -> str:
    """Join words, repairing Canva letter-spacing ("H a m b u rg e r")."""
    out: list[str] = []
    run: list[str] = []

    def flush() -> None:
        if run:
            out.append("".join(run))
            run.clear()

    for word in words:
        if len(word) == 1 and word.isalpha():
            run.append(word)
        else:
            flush()
            out.append(word)
    flush()
    return " ".join(out).strip()


def _entree(lines: list[str]) -> str:
    """Entree = first line, plus the second, plus a dangling third."""
    if not lines:
        return ""
    if lines[0].lower().startswith("no school"):
        return "No School"
    parts = [lines[0]]
    if len(lines) > 1 and not lines[1].lower().startswith("alt"):
        parts.append(lines[1])
        last = lines[1].rsplit(" ", 1)[-1].lower().strip(".,")
        if (
            len(lines) > 2
            and last in _DANGLING
            and not lines[2].lower().startswith("alt")
        ):
            parts.append(lines[2])
    # "Pizza / Tomato Soup" reads better than a bare join when
    # the second line is a separate item; a dangling join stays a space.
    if len(parts) == 2:
        first_last = parts[0].rsplit(" ", 1)[-1].lower()
        second_first = parts[1].split(" ", 1)[0].lower()
        if first_last in _DANGLING or second_first in ("with", "w/"):
            return f"{parts[0]} {parts[1]}"
        return f"{parts[0]} / {parts[1]}"
    return " ".join(parts)


def _month_year_from_filename(url: str) -> tuple[int, int] | None:
    name = url.rsplit("/", 1)[-1].lower()
    match = re.search(r"([a-z]+)[_-](20\d\d)", name)
    if match and match.group(1) in _MONTHS:
        return int(match.group(2)), _MONTHS[match.group(1)]
    match = re.search(r"(20\d\d)[_-]([a-z]+)", name)
    if match and match.group(2) in _MONTHS:
        return int(match.group(1)), _MONTHS[match.group(2)]
    return None


def _infer_month_year(
    cells: list[tuple[int, int]], today: date
) -> tuple[int, int] | None:
    """Match (day, weekday-column) pairs against months near today."""
    best: tuple[int, tuple[int, int]] | None = None
    for offset in range(-2, 4):
        year = today.year + (today.month - 1 + offset) // 12
        month = (today.month - 1 + offset) % 12 + 1
        days_in_month = calendar.monthrange(year, month)[1]
        score = sum(
            1
            for day, col in cells
            if day <= days_in_month and date(year, month, day).weekday() == col
        )
        if best is None or score > best[0]:
            best = (score, (year, month))
    if best and best[0] >= max(3, len(cells) - 2):
        return best[1]
    return None


def parse_menu_pdf(
    data: bytes, source_url: str = "", today: date | None = None
) -> dict[str, str]:
    """Parse the calendar PDF into {ISO date: entree or "No School"}."""
    today = today or date.today()
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        page = pdf.pages[0]
        words = page.extract_words()
        page_width, page_height = page.width, page.height

    headers = []
    for word in words:
        text = _WEEKDAY_ALIASES.get(word["text"].lower(), word["text"].lower())
        if text in WEEKDAYS:
            headers.append((WEEKDAYS.index(text), word))
    if len(headers) < 5:
        raise ValueError(f"weekday headers not found ({len(headers)} found)")
    headers.sort(key=lambda item: item[1]["x0"])
    centers = [(w["x0"] + w["x1"]) / 2 for _, w in headers]
    header_bottom = max(w["bottom"] for _, w in headers)
    # Right edge of the Friday column: midway to any sidebar text, else a
    # column-width past the Friday center. The menu grid ends ~78% across.
    col_width = (centers[-1] - centers[0]) / 4
    bounds = [0.0]
    bounds += [(centers[i] + centers[i + 1]) / 2 for i in range(4)]
    bounds.append(min(page_width, centers[-1] + col_width * 0.75))

    def column_of(word: dict) -> int | None:
        cx = (word["x0"] + word["x1"]) / 2
        for col in range(5):
            if bounds[col] <= cx < bounds[col + 1]:
                return col
        return None

    date_words = [
        w
        for w in words
        if re.fullmatch(r"\d{1,2}", w["text"])
        and 1 <= int(w["text"]) <= 31
        and w["top"] > header_bottom
        and column_of(w) is not None
    ]
    if len(date_words) < 10:
        raise ValueError(f"date cells not found ({len(date_words)} found)")
    row_tops = sorted({round(w["top"]) for w in date_words})

    cells = [(int(w["text"]), column_of(w)) for w in date_words]
    month_year = _month_year_from_filename(source_url) or _infer_month_year(
        cells, today
    )
    if month_year is None:
        raise ValueError("could not determine menu month/year")
    year, month = month_year
    days_in_month = calendar.monthrange(year, month)[1]

    menu: dict[str, str] = {}
    for word in date_words:
        day = int(word["text"])
        if day > days_in_month:
            continue
        col = column_of(word)
        next_rows = [t for t in row_tops if t > word["top"] + 5]
        y_bottom = next_rows[0] - 2 if next_rows else page_height
        cell_words = [
            w
            for w in words
            if column_of(w) == col and word["bottom"] - 1 < w["top"] < y_bottom
        ]
        grouped: dict[int, list[dict]] = defaultdict(list)
        for w in cell_words:
            grouped[round(w["top"] / 4)].append(w)
        lines = [
            _clean_line([w["text"] for w in sorted(group, key=lambda w: w["x0"])])
            for _, group in sorted(grouped.items())
        ]
        lines = [line for line in lines if line]
        entree = _entree(lines)
        if entree:
            menu[date(year, month, day).isoformat()] = entree
    if len(menu) < 10:
        raise ValueError(f"too few menu days parsed ({len(menu)})")
    return menu


def next_lunch(
    menu: dict[str, str], today: date, include_today: bool = True
) -> tuple[date, str] | None:
    """Next school day with a hot lunch, skipping weekends and No School."""
    for iso in sorted(menu):
        day = date.fromisoformat(iso)
        if day < today or (day == today and not include_today):
            continue
        if day.weekday() >= 5:
            continue
        if menu[iso].lower().startswith("no school"):
            continue
        return day, menu[iso]
    return None


def format_lunch(day: date, entree: str) -> str:
    """e.g. "Mon Jan 4 — Pizza / Tomato Soup"."""
    return f"{day:%a %b} {day.day} — {entree}"
