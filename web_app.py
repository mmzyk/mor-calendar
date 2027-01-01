"""
Flask web app for the MOR swim schedule.
Run: python web_app.py [--port PORT]
"""
import argparse
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import Flask, render_template, request, url_for, Response

from mor_schedule.ical import build_ics as _build_ics
from mor_schedule.source import load_snapshot
from mor_schedule.settings import TEAM_NAME, SHEET_ID
from mor_schedule.parsing import parse_date
from mor_schedule.queries import schedule_window, select_feed

app = Flask(__name__)
_EASTERN = ZoneInfo("America/New_York")
_SAVE_CSV = os.environ.get("SAVE_CSV", "").lower() in ("1", "true", "yes")
_CACHE_TTL_MINUTES = int(os.environ.get("CACHE_TTL_MINUTES", 5))

# Toggle to show/hide the notification banner announcing new features or changes.
_SHOW_BANNER = False
_BANNER_TEXT = "Corrected a bug that was preventing the early practices from showing correctly. If anything is still incorrect, please use the feedback form link at the bottom of the page. Also calendar integrations are now available."


def _resolve_display_date() -> date:
    """Return the date to display, from $DISPLAY_DATE if set, else today."""
    raw = os.environ.get("DISPLAY_DATE", "").strip()
    if not raw:
        return datetime.now(_EASTERN).date()
    parsed = parse_date(raw)
    if parsed is None:
        raise ValueError(f"DISPLAY_DATE={raw!r} could not be parsed; use YYYY-MM-DD or MM/DD/YYYY")
    return parsed


def _load_display_schedule():
    # A failed download takes precedence over an invalid DISPLAY_DATE.
    events, fetched_at = load_snapshot(max_age_minutes=_CACHE_TTL_MINUTES, save_csv=_SAVE_CSV)
    return events, fetched_at, _resolve_display_date()


@app.route("/")
def index():
    try:
        events, fetched_at, today = _load_display_schedule()
        cache_updated_at = datetime.fromtimestamp(fetched_at, tz=_EASTERN).strftime("%-I:%M %p ET") if fetched_at else None
    except RuntimeError as e:
        return f"<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Error</title></head><body><pre>Error fetching schedule: {e}</pre></body></html>", 503
    except ValueError as e:
        return f"<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Error</title></head><body><pre>Configuration error: {e}</pre></body></html>", 500

    days, all_groups = schedule_window(events, today)

    # Honor the proxy's scheme (e.g. Heroku terminates TLS) so the
    # subscribe URL shown to parents is https, not http.
    scheme = request.headers.get("X-Forwarded-Proto", request.scheme).split(",")[0].strip()
    ics_url = url_for("schedule_ics", _external=True, _scheme=scheme)
    group_ics_urls = [(g, url_for("schedule_ics", group=g, _external=True, _scheme=scheme)) for g in all_groups]

    return render_template(
        "index.html",
        team_name=TEAM_NAME,
        show_banner=_SHOW_BANNER,
        banner_text=_BANNER_TEXT,
        today=today,
        is_today=(today == datetime.now(_EASTERN).date()),
        all_groups=all_groups,
        first_day=days[0],
        upcoming=days[1:],
        ics_url=ics_url,
        group_ics_urls=group_ics_urls,
        sheet_url=f"https://docs.google.com/spreadsheets/d/{SHEET_ID}",
        cache_ttl_minutes=_CACHE_TTL_MINUTES,
        cache_updated_at=cache_updated_at,
        team_website=f"https://www.marlinsofraleigh.com/",
        # URLs to other site schedules
        raleigh_url="https://docs.google.com/document/d/1azKUBB-ClFEgrFLY5skmazETnSMSZRmS/edit?ouid=109441889789619255389&rtpof=true&sd=true&usp=sharing",
        riverwood_url="https://docs.google.com/spreadsheets/d/10Sx_sgIKxvQ8ULZxEqWy3xeqhc69QwOFdd_oYvF-rTc/edit",
        silverton_url="https://docs.google.com/spreadsheets/d/102A50iMHqslIHU8__UL_dhjtERMLjzeWkF0Jo1rHORc/edit",
    )


@app.route("/schedule.ics")
def schedule_ics():
    try:
        events, _, today = _load_display_schedule()
    except RuntimeError as e:
        return Response(f"Error fetching schedule: {e}", status=503, mimetype="text/plain")
    except ValueError as e:
        return Response(f"Configuration error: {e}", status=500, mimetype="text/plain")

    group = request.args.get("group", "").strip()
    events, canonical = select_feed(events, today, group)
    group_label = canonical or group or "All Groups"

    return Response(
        _build_ics(events, group=group_label),
        mimetype="text/calendar",
        headers={"Content-Disposition": 'inline; filename="mor-swim-schedule.ics"'},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MOR Swim Schedule web server")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8080)), help="Port to listen on (default: 8080 or $PORT)")
    args = parser.parse_args()
    app.run(host="0.0.0.0", port=args.port)
