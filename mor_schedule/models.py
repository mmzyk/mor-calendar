from datetime import date
from typing import TypedDict


class Practice(TypedDict):
    date: date
    date_raw: str
    day_of_week: str
    group: str
    time: str
    location: str
    notes: str
