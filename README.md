# Hot Lunch (Home Assistant custom integration)

`sensor.next_hot_lunch` shows the next school day's hot lunch from a
school's monthly menu PDF, e.g. `Mon Jan 4 — Pizza / Tomato Soup`.

Works with one-page calendar-style menu PDFs (weekday headers across the
top, a date number in each cell, entrée first) linked from a web page.

How it stays current, with no outside help:

- Checks the menu page **at most once a week**, finds the menu PDF link
  (filename matched against your keywords), and downloads the PDF only
  if the link changed (monthly).
- Parses the whole month by word coordinates (pdfplumber) and caches it
  in `hot_lunch_cache.json` in the HA config folder.
- Answers daily from the cache: skips weekends and "No School" days;
  before 1 PM it shows today's lunch, after 1 PM the next school day's.
- If a refresh fails it keeps serving the cached month and logs a warning.
- Attributes: `next_date`, `entree`, `menu` (whole month), `source_url`,
  `fetched_at`.

## Install

### Option A — Marketplace custom repository (recommended)
1. In HA: Settings → Marketplace → ⋮ → Custom repositories → add
   `https://github.com/Parochus-glitch/hot-lunch`, category **Integration**.
2. Install **Hot Lunch**, restart Home Assistant.
3. Settings → Devices & services → Add integration → **Hot Lunch** →
   enter your school's lunch-menu page URL, e.g.
   `https://example.org/lunch-menu`, and adjust the PDF filename keywords
   if needed (default: `elementary lunch`).

### Option B — manual copy
1. Copy `custom_components/hot_lunch/` into your HA config folder so you
   have `<config>/custom_components/hot_lunch/manifest.json`.
2. Restart Home Assistant.
3. Settings → Devices & services → Add integration → **Hot Lunch**.

HA installs the one dependency (`pdfplumber`) automatically on first setup.

## Dashboard card

```yaml
type: entity
entity: sensor.next_hot_lunch
name: Next hot lunch
```
