from .config import load_config

CONFIG = load_config()

SHEET_ID = CONFIG.text("team.sheet_id", "SHEET_ID", "1mudmCQkme9X2MFTCLCB2_sCmyJD6z8UqvmcdGcWGY7k")
SHEET_PAGE_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}"
SHEET_URL = f"{SHEET_PAGE_URL}/export?format=csv&id={SHEET_ID}"
TEAM_TIMEZONE = CONFIG.timezone()
TEAM_NAME = CONFIG.text("team.name", "TEAM_NAME", "MOR North Raleigh Swim Team")

# The year-round training groups. These are always listed in the group box —
# even during rest/taper weeks when they have no practice — so parents can see
# and subscribe to their swimmer's group regardless of the current week. Other
# groups (seasonal programs like Masters/Swim League, and one-off entries like a
# pre-season clinic) are "transient": they appear only in weeks they're active.
# Listed in the canonical display order used for the group box.
CORE_GROUPS = CONFIG.groups([
    "Senior Elite",
    "Senior 3", "Senior 2", "Senior 1",
    "AG 4", "AG 3", "AG 2", "AG 1 A", "AG 1 B",
])
