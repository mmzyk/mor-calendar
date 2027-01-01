"""
Flask web app for the MOR swim schedule.
Run: python web_app.py [--port PORT]
"""
import argparse
from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import Flask, render_template, request, url_for, Response

from mor_schedule.ical import build_ics as _build_ics
from mor_schedule.source import load_snapshot
from mor_schedule import web_settings
from mor_schedule.settings import TEAM_NAME, TEAM_TIMEZONE, SHEET_PAGE_URL
from mor_schedule.parsing import parse_date
from mor_schedule.queries import schedule_window, select_feed

app = Flask(__name__)
_TEAM_ZONE = ZoneInfo(TEAM_TIMEZONE)


def _resolve_display_date() -> date:
    """Return the date to display, from $DISPLAY_DATE if set, else today."""
    raw = web_settings.display_date_override()
    if not raw:
        return datetime.now(_TEAM_ZONE).date()
    parsed = parse_date(raw)
    if parsed is None:
        raise ValueError(f"DISPLAY_DATE={raw!r} could not be parsed; use YYYY-MM-DD or MM/DD/YYYY")
    return parsed


def _load_display_schedule():
    # A failed download takes precedence over an invalid DISPLAY_DATE.
    events, fetched_at = load_snapshot(max_age_minutes=web_settings.CACHE_TTL_MINUTES, save_csv=web_settings.SAVE_CSV)
    return events, fetched_at, _resolve_display_date()


@app.route("/")
def index():
    try:
        events, fetched_at, today = _load_display_schedule()
        time_format = "%-I:%M %p ET" if TEAM_TIMEZONE == "America/New_York" else "%-I:%M %p %Z"
        cache_updated_at = datetime.fromtimestamp(fetched_at, tz=_TEAM_ZONE).strftime(time_format) if fetched_at else None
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
        show_banner=web_settings.SHOW_BANNER,
        banner_text=web_settings.BANNER_TEXT,
        today=today,
        is_today=(today == datetime.now(_TEAM_ZONE).date()),
        all_groups=all_groups,
        first_day=days[0],
        upcoming=days[1:],
        ics_url=ics_url,
        group_ics_urls=group_ics_urls,
        sheet_url=SHEET_PAGE_URL,
        cache_ttl_minutes=web_settings.CACHE_TTL_MINUTES,
        cache_updated_at=cache_updated_at,
        **web_settings.NAVIGATION,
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
    parser.add_argument("--port", type=int, help="Port to listen on (overrides PORT and server.port)")
    args = parser.parse_args()
    app.run(host="0.0.0.0", port=args.port if args.port is not None else web_settings.server_port())
