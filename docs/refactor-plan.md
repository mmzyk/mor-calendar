# Schedule refactor proposal

**Decision for review** — Keep the two entry points and extract a small Python package called `mor_schedule`. Give the CLI, HTML page and calendar feed shared schedule queries. Isolate Google Sheets and caching behind a loader. Keep existing commands, URLs, output and dependencies throughout the migration.

## Where the boundaries go

| Responsibility | Current location | Proposed owner |
| --- | --- | --- |
| Fetch and decode CSV, optionally save it, manage freshness | `swim_schedule.py` fetch and cache globals | `mor_schedule/source.py` |
| Interpret weekly rows, continuation sessions and weekday-based years | `swim_schedule.py:145` and helpers | `mor_schedule/parser.py` |
| Select dates, group sessions, determine visible groups and feed eligibility | `swim_schedule.py:297–361`, interactive loop, both Flask routes and Jinja | `mor_schedule/queries.py` |
| Parse user dates and practice time ranges | `swim_schedule.py:226–296` and interactive shortcuts | `mor_schedule/parsing.py` with separate functions for each input format |
| Prompt, print and set exit status | `swim_schedule.py:364` onward | Keep in `swim_schedule.py` |
| Read environment and request values, build URLs, format timestamps and return HTTP responses | `web_app.py` | Keep in `web_app.py` |
| Render HTML and manage browser preferences | `templates/index.html` | Keep Jinja and browser behavior in the presentation layer |
| Encode selected events as iCalendar | `web_app.py:93–139` | `mor_schedule/ical.py` |

Only the entry points wire the loader to the queries and presenters. The loader calls the grid parser. Logic accepts data and explicit dates, with no Flask, network, filesystem, terminal, calendar library or cache access. Keep the package initializer empty so running the CLI never imports web dependencies. Supply the current year as a fallback for undated sheets at the parser boundary.

## Shared logic contracts

- **`day_schedule(events, date)`** returns the date, session count and ordered groups. Each group carries its original name, whether it is named, and all sessions in sheet order. An empty name or “All Swimmers” has no visible label or filter key. Count sessions even when multiple sessions share a group.
- **`schedule_window(events, start)`** returns eight consecutive day results, including empty days, plus the group list. Use the full sheet to identify known core groups in configured order. Append other named groups active in the window in first sheet appearance order. For populated days, expose absent groups in that list’s order. This replaces the two active-group calculations in `templates/index.html:242–250` and `:272–277`. The web page renders placeholders and the CLI skips empty upcoming days. A completely empty day keeps its existing empty message.
- **`select_feed(events, today, group)`** returns ordered events and the matched canonical group name if available. Include today minus seven days and every later date, with no upper limit. Trim the filter and compare case-insensitively. The presenter uses the requested spelling for an unknown group and “All Groups” for no filter. Never derive the feed from the eight-day window.
- **`parse_lookup(text, today)`** handles interactive shortcuts and missing years. Keep the existing date argument and DISPLAY_DATE formats separate from those shortcuts.

Use the existing seven-key event dictionaries with a shared TypedDict initially. Preserve raw time text for display and UID generation. New query results can be small dataclasses. Leave date formatting, punctuation, HTML attributes, calendar titles and encoding to the presenters.

## Migration and review gates

Each step should be a separately reviewable change. Run `python3 -m unittest discover tests` after each step. The pre-refactor baseline is **117 passing tests**.

1. **Capture observable behavior first.** Feed one fixed weekly grid through the current interfaces with mocked downloads and fixed dates. Cover multiple sessions, All Swimmers, a resting core group, a transient group, an empty day and the eighth day. Capture CLI stdout, prompts and exit codes for success, bad input, empty data and fetch failure. Record HTML group order, filter attributes and placeholders. Compare parsed calendar fields with a fixed clock, including exact UIDs, daylight saving offsets, all-day fallback, cutoff boundaries and unmatched filters.
2. **Extract queries behind the existing functions.** Move grouping and selection first. Test the contracts directly without Flask. Switch the CLI and HTML route to the same window, then replace the duplicated Jinja conditions. Preserve CLI local today and web Eastern today with DISPLAY_DATE override. Check that neither interface mutates cached records.
3. **Separate loading and parsing.** Move sheet parsing and input parsing with their existing tests. Have the web loader return events and fetch time together. Test cache hits, expiry, empty results, failed refresh and optional CSV writes with a fake clock and fetch function. Preserve uncached CLI fetches, the web default of five minutes and the loader default of thirty. CSV saving is opt-in via --save-csv or SAVE_CSV in the current code, despite the repository guide saying it always writes.
4. **Extract calendar presentation and simplify Flask.** Share request-independent loading and date resolution across routes while retaining fetch-before-date error precedence. Keep 503 fetch errors and 500 configuration errors in HTML for the page and plain text for the feed. Verify calendar response headers, proxy-aware subscription links and `gunicorn web_app:app`. Preserve existing imports via re-exports where needed. Update mocks at the lookup site and keep end-to-end fixture checks through both entry points.
5. **Review the integrated result.** Compare the same fixtures before and after. Smoke-test both CLI modes, both routes, saved filters, no-practice toggle, theme, collapsible sections and copy links. Check keyboard access, live announcements, semantic markup and contrast against the repository accessibility rules. Update the architecture notes and commands in the docs.

## Other cleanup options

| Option | Recommendation and trade-off |
| --- | --- |
| Consolidate group enumeration | Do during query extraction. One ordered unique-name helper can accept either all events or a filtered iterable. Test that filtering happens before deduplication. |
| Split inline CSS and JavaScript into static assets | Use a separate follow-up so browser regressions are easier to isolate. Keep storage keys, selectors, script timing and accessibility behavior stable. |
| Replace event dictionaries with immutable records | Defer until callers are inventoried. This would help prevent accidental cache edits, but changes dictionary access and test fixtures. |
| Index events by date | Defer until measured. Eight scans are easy to understand. An index must still preserve sheet order for transient groups. |
| Centralize settings | Keep shared sheet and team values in a small settings module. Keep Flask-only environment reads and banner content out of the CLI import path. |

Keep behavior changes out of this refactor. In particular, changing the CLI timezone, caching empty schedules, serving stale data on errors or revising calendar UID rules would each need a separate decision.
