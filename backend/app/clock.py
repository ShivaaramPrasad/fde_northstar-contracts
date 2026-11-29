from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from .config import settings

BUSINESS_TZ = "Asia/Kolkata"


def today(tz: str = BUSINESS_TZ) -> date:
    """Notice dates are plain dates compared with today in the business timezone (pinnable with NORTHSTAR_TODAY)."""
    if settings.today:
        return date.fromisoformat(settings.today)
    return datetime.now(ZoneInfo(tz)).date()


def now() -> datetime:
    return datetime.now(timezone.utc)
