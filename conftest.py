from __future__ import annotations  # first line of the file

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from scheduling.models import ActivityType, Session

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def member(db: None) -> User:
    return User.objects.create_user(username="alex", password="pw")


@pytest.fixture
def other_member(db: None) -> User:
    return User.objects.create_user(username="sam", password="pw")


@pytest.fixture
def club(db: None) -> Club:
    return Club.objects.create(name="Queen West Tennis", time_zone="America/Toronto")


@pytest.fixture
def make_session(club: Club) -> Callable[..., Session]:
    def _make(**overrides: Any) -> Session:
        fields: dict[str, Any] = {
            "club": club,
            "activity_type": ActivityType.RUN_CLUB,
            "title": "Sunday 5K",
            "starts_at": NOW + timedelta(days=2),
            "ends_at": NOW + timedelta(days=2, hours=1),
            "capacity": 4,
            "booking_opens_at": NOW - timedelta(days=1),
        }
        fields.update(overrides)
        return Session.objects.create(**fields)

    return _make


@pytest.fixture
def api_client(member: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=member)
    return client


if TYPE_CHECKING:
    from bookings.models import Booking


class FakeNotifier:
    """Test adapter: records notifications instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, int]] = []

    def partner_invited(self, booking: Booking) -> None:
        self.sent.append(("partner_invited", booking.pk))

    def booking_confirmed(self, booking: Booking) -> None:
        self.sent.append(("booking_confirmed", booking.pk))


@pytest.fixture
def notifier() -> FakeNotifier:
    return FakeNotifier()


# ----- Password Hashing -----


@pytest.fixture(autouse=True)
def fast_password_hasher(settings: Any) -> None:  # pytest-django's settings fixture
    """Argon2 is deliberately slow; test passwords protect nothing."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
