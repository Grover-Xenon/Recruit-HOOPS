"""US Eastern without requiring tzdata (which Windows Python may not include)."""
from datetime import date, datetime, time, timedelta, timezone, tzinfo


def _sunday(year, month, day):
    value = datetime(year, month, day)
    return value + timedelta(days=(6 - value.weekday()) % 7)


class Eastern(tzinfo):
    """US DST rules since 2007, including the repeated autumn hour."""

    def dst(self, dt):
        if dt is None:
            return timedelta(0)
        start = _sunday(dt.year, 3, 8).replace(hour=2)
        end = _sunday(dt.year, 11, 1).replace(hour=2)
        local = dt.replace(tzinfo=None)
        if start + timedelta(hours=1) <= local < end - timedelta(hours=1):
            return timedelta(hours=1)
        if end - timedelta(hours=1) <= local < end:
            return timedelta(0) if dt.fold else timedelta(hours=1)
        if start <= local < start + timedelta(hours=1):
            return timedelta(hours=1) if dt.fold else timedelta(0)
        return timedelta(0)

    def utcoffset(self, dt):
        return timedelta(hours=-5) + self.dst(dt)

    def tzname(self, dt):
        return "EDT" if self.dst(dt) else "EST"

    def fromutc(self, dt):
        raw = dt.replace(tzinfo=None)
        start = _sunday(dt.year, 3, 8).replace(hour=7)
        end = _sunday(dt.year, 11, 1).replace(hour=6)
        daylight = start <= raw < end
        result = raw + timedelta(hours=-4 if daylight else -5)
        return result.replace(tzinfo=self, fold=int(end <= raw < end + timedelta(hours=1)))


ET = Eastern()


def now_eastern():
    return datetime.now(timezone.utc).astimezone(ET)


def cutoff_for(day: date):
    return datetime.combine(day + timedelta(days=1), time(4), ET)
