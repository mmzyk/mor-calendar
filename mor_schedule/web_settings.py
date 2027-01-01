"""Web-only settings. The CLI never reads server environment variables."""
import os

SAVE_CSV = os.environ.get("SAVE_CSV", "").lower() in ("1", "true", "yes")
CACHE_TTL_MINUTES = int(os.environ.get("CACHE_TTL_MINUTES", 5))

# Toggle to show/hide the notification banner announcing new features or changes.
SHOW_BANNER = False
BANNER_TEXT = "Corrected a bug that was preventing the early practices from showing correctly. If anything is still incorrect, please use the feedback form link at the bottom of the page. Also calendar integrations are now available."


NAVIGATION = {
    "team_website": "https://www.marlinsofraleigh.com/",
    "raleigh_url": "https://docs.google.com/document/d/1azKUBB-ClFEgrFLY5skmazETnSMSZRmS/edit?ouid=109441889789619255389&rtpof=true&sd=true&usp=sharing",
    "riverwood_url": "https://docs.google.com/spreadsheets/d/10Sx_sgIKxvQ8ULZxEqWy3xeqhc69QwOFdd_oYvF-rTc/edit",
    "silverton_url": "https://docs.google.com/spreadsheets/d/102A50iMHqslIHU8__UL_dhjtERMLjzeWkF0Jo1rHORc/edit",
}


def display_date_override() -> str:
    """Read on each request so the override can change after app initialization."""
    return os.environ.get("DISPLAY_DATE", "").strip()


def server_port() -> int:
    """Only the standalone server needs PORT."""
    return int(os.environ.get("PORT", 8080))
