from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, available_timezones


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime | None) -> datetime | None:
    """Stored dates are UTC; older code wrote them without saying so."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def valid_zone(name: str) -> bool:
    return name in available_timezones()


def local_date(when: datetime, tz: str | None) -> date:
    return aware(when).astimezone(zone(tz)).date()
