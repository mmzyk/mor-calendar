from datetime import date

GRID = [
    ["March 2026"],
    ["Feb 23-Mar 1", "Mon. 2/23"],
    ["Senior 3", "5-6am"],
    ["March 2-8", "Mon. 3/2"],
    ["Senior Elite", "5-6am"],
    ["March 9-15", "Mon. 3/9"],
    ["Senior Elite", "5-6am"],
    ["", "3-4pm"],
    ["All Swimmers", "Meet"],
    ["March 16-22", "Mon. 3/16", "Tues. 3/17"],
    ["Clinic", "10-11am"],
    ["Later", "", "1-2pm"],
]
TODAY = date(2026, 3, 9)


def fixture_events():
    """Minimal parsed-event dicts matching parse_schedule() output shape."""
    def ev(d, group, time_str):
        return {
            "date": d,
            "date_raw": d.strftime("%m/%d/%Y").lstrip("0").replace("/0", "/"),
            "day_of_week": d.strftime("%A"),
            "group": group,
            "time": time_str,
            "location": "",
            "notes": "",
        }
    return [
        ev(date(2026, 6, 1), "Senior Elite", "3:30-5:30pm OPT +wts"),   # EDT (UTC-4)
        ev(date(2026, 1, 15), "AG 4", "5:00-6:30am GWC"),               # EST (UTC-5)
        ev(date(2026, 6, 2), "Senior 1", "Qualifier Meet"),             # unparseable -> all-day
    ]
