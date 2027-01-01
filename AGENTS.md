# AGENTS.md

This file provides guidance to Codex (Codex.ai/code) when working with code in this repository.

## Commands

Run the CLI interactively:
```bash
python swim_schedule.py
```

Look up a specific date:
```bash
python swim_schedule.py 3/25/2026
```

Run the web server (serves today's schedule at http://localhost:8080):
```bash
python web_app.py
python web_app.py --port 9000  # custom port
DISPLAY_DATE=2026-06-01 python web_app.py  # pin to a specific date
```

## Codex Cloud and CI

Use Python 3.13 (see `runtime.txt`). Set the cloud environment's install
command to the same command GitHub Actions runs from the repository root:

```bash
bash scripts/setup-cloud.sh
```

Run setup with network access for pip, Chromium and Linux system packages.
It installs `requirements-dev.txt` into the active Python environment.
For local development, see the installation instructions in `README.md`.

Run the full suite before handing off changes for review:

```bash
python3 -m unittest discover tests -v
```

Tests use fixtures and mocks. They need no Google credentials, live sheet
or running Flask server. Check for skipped browser tests if Playwright
is missing. GitHub Actions runs the suite on pull requests and pushes to
`main`. To focus on a single area, run:

```bash
python3 -m unittest tests.test_parser.TestParseSchedule
python3 -m unittest tests.test_browser
```

## Architecture

`swim_schedule.py` is the CLI and `web_app.py` serves Flask routes.
Both use the shared `mor_schedule` package. Browser assets live in `static/`.

### Data flow

1. `source.py` fetches the public Google Sheet as CSV and caches the parsed schedule in memory for 30 minutes by default. Disk CSV output is optional.
2. `parser.py` converts the grid into `Practice` dictionaries defined in `models.py`.
3. `queries.py` filters practices for display. The web app renders `templates/index.html` and uses `ical.py` for calendar feeds.

### Sheet format (critical to understand)

The Google Sheet uses a **weekly grid layout**, not a flat table. The parser handles this with row-type detection:

- **Week header rows** (col0 matches `_WEEK_RANGE_RE`): e.g. `"April 6-12"` or `"Jan29-Feb4"`. Cols 1–7 contain day+date cells like `"Mon. 4/6"`.
- **Group rows** (col0 = group name like `"Senior Elite"`): cols 1–7 contain practice times for Mon–Sun of the current week block.
- **Continuation rows** (col0 empty): treated as a second session for the previous group — both sessions are emitted as separate events.
- **Blank rows**: skipped.

### Year resolution

The sheet spans multiple years. `_parse_day_cell()` resolves the correct year for each cell by matching the day-of-week abbreviation (e.g. `Mon.`) against the M/D date — it searches `title_year` first, then expands outward up to ±3 years to find the year where that date actually falls on the labeled weekday.

`_extract_year()` finds the title year from the first few rows (looks for a 4-digit year like `"March - April 2026"`).

### Configuration

Settings are resolved at startup. Command-line options take precedence
over environment variables, then `config.toml`, then Python defaults.
See `mor_schedule/config.py` for validation, `settings.py` for shared
team settings and `web_settings.py` for web options.

### Tests

Tests use `unittest` (stdlib) with `unittest.mock` for network calls — no internet connection required. The `TestParseSchedule._week_block()` helper builds minimal grid-format CSV fixtures for testing the parser.

## Accessibility (WCAG 2.1 AA)

Apply these rules to any change touching `templates/index.html`:

- **Emoji:** Decorative emoji (used for visual flair) → `<span aria-hidden="true">🏊</span>`. Emoji that carry meaning in a sentence → `<span role="img" aria-label="description">🥽</span>`.
- **Interactive elements:** Use `<button>` for anything that triggers an action. Never use `<a>` without an `href` as a button — it isn't keyboard-focusable.
- **Color contrast:** Text must meet 4.5:1 against its background. The current muted grey is `#6b6b6b` (5:1 on white) — do not go lighter.
- **Semantic structure:** Use `<dl>/<dt>/<dd>` for key-value data (group, time, location). Use `<main>` and `<footer>` landmarks. Use heading levels in order.
- **Dynamic content:** If JS updates visible content in response to user input, announce the change via an `aria-live="polite"` region.
- **New images or icons:** Always provide alt text or `aria-label`; use `aria-hidden="true"` only if the surrounding text already conveys the meaning.

## Git branches

- Check the current branch before every commit. Use an existing task branch or create one if needed.
- Commit directly to `main` only when the user explicitly requests it for the current task. This rule applies to all agents and worktrees.

## Multiple agents and Git worktrees

- Keep small, straightforward changes with a single agent.
- Use multiple agents for independent tasks that can run in parallel.
- Give each agent a separate Git worktree when agents edit code concurrently.
- Review the integrated changes and run the test suite before declaring the work complete.
- After successful integration, remove temporary worktrees created for the task once all changes are accounted for.

## Git Commit Style
- Use Conventional Commits format: `type(scope): description`
- Types: feat, fix, docs, chore, refactor, test
- Keep subject line under 72 characters
- Use imperative mood: "add feature" not "added feature"
- Include a body for non-trivial changes explaining *why*, not *what*
