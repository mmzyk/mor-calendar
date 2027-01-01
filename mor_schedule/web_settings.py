"""Web-only settings. The CLI never reads server environment variables."""
from .settings import CONFIG

SAVE_CSV = CONFIG.boolean("cache.save_csv", "SAVE_CSV", False)
CACHE_TTL_MINUTES = CONFIG.integer("cache.ttl_minutes", "CACHE_TTL_MINUTES", 5)
SHOW_BANNER = CONFIG.boolean("banner.enabled", "SHOW_BANNER", False)
BANNER_TEXT = CONFIG.text(
    "banner.message", "BANNER_TEXT",
    "Corrected a bug that was preventing the early practices from showing correctly. If anything is still incorrect, please use the feedback form link at the bottom of the page. Also calendar integrations are now available.",
    allow_empty=True,
)

_DEFAULT_LINKS = {
    "team_website": "https://www.marlinsofraleigh.com/",
    "raleigh_url": "https://docs.google.com/document/d/1azKUBB-ClFEgrFLY5skmazETnSMSZRmS/edit?ouid=109441889789619255389&rtpof=true&sd=true&usp=sharing",
    "riverwood_url": "https://docs.google.com/spreadsheets/d/10Sx_sgIKxvQ8ULZxEqWy3xeqhc69QwOFdd_oYvF-rTc/edit",
    "silverton_url": "https://docs.google.com/spreadsheets/d/102A50iMHqslIHU8__UL_dhjtERMLjzeWkF0Jo1rHORc/edit",
}
NAVIGATION = {key: CONFIG.navigation_url(key, url) for key, url in _DEFAULT_LINKS.items()}


def display_date_override() -> str:
    """Read on each request so the override can change after app initialization."""
    return CONFIG.display_date()


def server_port() -> int:
    """Only the standalone server needs PORT."""
    return CONFIG.integer("server.port", "PORT", 8080, maximum=65535)
