"""Standalone parser test.

Usage:
    python test_parser.py <path-to-menu.pdf>
    python test_parser.py <menu-page-url> [keywords]

Requires pdfplumber (pip install pdfplumber).
"""

import sys
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent / "custom_components" / "hot_lunch")
)
from parser import find_menu_pdf, format_lunch, next_lunch, parse_menu_pdf  # noqa: E402


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read()


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        return
    arg = sys.argv[1]
    keywords = sys.argv[2] if len(sys.argv) > 2 else "elementary lunch"
    if arg.startswith("http"):
        html = fetch(arg).decode("utf-8", "ignore")
        source = find_menu_pdf(html, arg, keywords)
        assert source, "menu PDF not found on page"
        print("PDF:", source)
        data = fetch(source)
    else:
        source = Path(arg).name
        data = Path(arg).read_bytes()

    menu = parse_menu_pdf(data, source, today=date.today())
    for iso in sorted(menu):
        print(iso, menu[iso])
    assert menu, "no days parsed"
    nxt = next_lunch(menu, date.today())
    print("Next lunch:", format_lunch(*nxt) if nxt else None)
    print("OK")


if __name__ == "__main__":
    main()
