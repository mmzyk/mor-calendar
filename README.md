# 🏊 Swim Team Practice Schedule Viewer

A simple Python app that reads the **MOR North Raleigh Swim Team** practice
schedule directly from the coaches' public Google Sheet and tells parents
exactly when practice is — today, tomorrow, or any date they choose.

---

## Requirements

- **Python 3.10+**
- **Flask** (`pip install -r requirements.txt`)
- An internet connection (to fetch the live Google Sheet)

---

## Usage

### Web server
```bash
python web_app.py
python web_app.py --port 9000  # custom port (default: 8080)
```
Opens a page at `http://localhost:8080` showing today's practice schedule and a 7-day summary. The schedule is cached in memory between Google Sheets fetches; the TTL defaults to 5 minutes and can be changed with the `CACHE_TTL_MINUTES` environment variable.

### Interactive CLI (recommended for date lookups)
```bash
python swim_schedule.py
```
The app will:
1. Show today's practice time(s) instantly
2. Display a 7-day upcoming practice summary
3. Let you type any date to look up

### Look up a specific date directly
```bash
python swim_schedule.py 3/25/2026
python swim_schedule.py "March 25, 2026"
python swim_schedule.py 2026-03-25
```

---

## Date input formats accepted (interactive mode)
| You type          | Interpreted as       |
|-------------------|----------------------|
| `today`           | Today's date         |
| `tomorrow`        | Tomorrow's date      |
| `3/25`            | March 25, this year  |
| `3/25/2026`       | March 25, 2026       |
| `March 25`        | March 25, this year  |
| `March 25, 2026`  | March 25, 2026       |
| `2026-03-25`      | March 25, 2026       |

---

## How it works

The app fetches the Google Sheet as a CSV export (`/export?format=csv`), then parses its **weekly grid layout**:
- Each week block has a header row (e.g. `"April 6-12"`) followed by group rows (e.g. `"Senior Elite"`) whose columns 1–7 contain practice times for Mon–Sun
- Dates are resolved per-cell using the day-of-week label (e.g. `"Mon. 4/6"`), correctly handling sheets that span multiple years
- Cells containing `"No Practice"` or blank are skipped

> **No API key required.** The sheet is publicly readable, so the app uses
> the standard Google Sheets CSV export URL.

---

## Deploying to Railway

[Railway](https://railway.app) is an easy way to host the web app publicly. The repo already includes the required `Procfile` and `runtime.txt`.

### Steps

1. **Sign in** at [railway.app](https://railway.app) with your GitHub account.
2. Click **New Project** → **Deploy from GitHub repo** and select this repo.
3. Once deployed, go to **Settings → Networking → Generate Domain** to get a public URL.

Railway injects a `PORT` environment variable automatically; the app reads it at startup, so no configuration is needed.

### Local vs. Railway

| Context | How it starts | Port |
|---------|--------------|------|
| Local | `python web_app.py` | 8080 (or `--port N`) |
| Local with `$PORT` | `PORT=9000 python web_app.py` | 9000 |
| Railway | `gunicorn web_app:app` (via `Procfile`) | Railway-assigned `$PORT` |

---

## Running the tests

Install the development dependencies and headless Chromium once in your Python environment.

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install chromium --only-shell
```

Run the full suite, including browser tests, with Python statement and branch coverage.

```bash
python3 -m coverage run -m unittest discover tests -v
python3 -m coverage report
python3 -m coverage html
```

Open `htmlcov/index.html` for per-file results. The combined percentage counts executed statements and branch paths in the Python application. Browser tests exercise the rendered HTML and JavaScript separately. They use isolated Chromium pages, mocked sheet data and a simulated clipboard. No live server or internet connection is needed after installation.

For a quick run without coverage, use `python3 -m unittest discover tests`. If Playwright is absent, unittest reports the browser module as skipped. With Playwright installed, missing Chromium is a test failure.

Test files follow the application modules. For example, run `python3 -m unittest tests.test_parser.TestParseSchedule` for the grid parser or `python3 -m unittest tests.test_browser` for Chromium alone.

---

## CSV cache

The raw CSV from Google Sheets can optionally be saved to `schedule_cache.csv` for inspection. It is off by default.

```bash
# CLI
python swim_schedule.py --save-csv
python swim_schedule.py 3/25/2026 --save-csv

# Web server
SAVE_CSV=1 python web_app.py
```

This file is excluded from version control.

---

## Schedule architecture

- `mor_schedule/source.py` downloads CSV and caches parsed events with their fetch timestamp. The web app uses a five-minute cache by default. Direct calls to the loader default to 30 minutes. The CLI downloads once per run.
- `mor_schedule/parser.py` reads the weekly grid into the practice dictionaries defined in `models.py`. `parsing.py` handles user input and time ranges.
- `mor_schedule/queries.py` selects and groups sessions. The CLI and web page share an eight-day window. Calendar subscriptions include the previous seven days and all future events.
- `swim_schedule.py` handles terminal output and prompts. `web_app.py` handles HTTP requests and renders `templates/index.html`. `mor_schedule/ical.py` encodes calendar subscriptions.

The page loads `static/js/initialize.js` in the head to set up analytics and apply the saved theme before rendering. Styles live in `static/css/schedule.css`. The script at `static/js/schedule.js` runs after the markup and handles filtering, preferences and calendar copying.

## Configuration

`mor_schedule/web_settings.py` contains web cache defaults, environment settings, navigation links and banner text. The CLI does not load this module.

`mor_schedule/settings.py` defines the sheet, team name, timezone and core training groups.

```python
SHEET_ID  = "1mudmCQkme9X2MFTCLCB2_sCmyJD6z8UqvmcdGcWGY7k"   # Google Sheet ID
TEAM_NAME = "MOR North Raleigh Swim Team"                       # Displayed in header
```

---

## Sample output

```
========================================================
  🏊  MOR North Raleigh Swim Team
      Practice Schedule Viewer
========================================================

  Fetching schedule from Google Sheets…
  ✔  Loaded 42 practice session(s)
     covering Mar 01 – Apr 30, 2026

📅  Saturday, March 21, 2026 (Today)
--------------------------------------------------------
  ✔  1 practice session(s) found:

    🕐  Time     : 8:00 AM – 9:30 AM
    👥  Group    : Age Group
    📍  Location : North Raleigh Aquatic Center

────────────────────────────────────────────────────────
  📆  Upcoming practices (next 7 days):

  Sun Mar 22: No practice
  Mon Mar 23: 5:30 PM – 7:00 PM [Senior]
  ...
```
