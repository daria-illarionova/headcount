from zoneinfo import available_timezones

from django.core.exceptions import ValidationError


def validate_time_zone(value: str) -> None:
    """Accept only IANA zone names like 'America/Toronto', never offsets like '-05:00'."""
    if value not in available_timezones():
        raise ValidationError(f"{value!r} is not an IANA time zone name.")
