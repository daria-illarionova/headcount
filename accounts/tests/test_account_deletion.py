"""Deleting an account cancels future bookings, keeps history, and closes every way back in."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from accounts.services import delete_account
from bookings.models import Booking, BookingStatus
from bookings.services import create_booking
from conftest import NOW, FakeNotifier
from scheduling.models import Session

MakeSession = Callable[..., Session]
PASSWORD = "tangerine kayak harbour"


@pytest.mark.django_db
def test_delete_account_anonymizes_and_cancels_future_bookings(
    member: User, make_session: MakeSession
) -> None:
    upcoming = create_booking(
        session_id=make_session().pk,
        member=member,
        partner_id=None,
        now=NOW,
        notifier=FakeNotifier(),
    )

    delete_account(user=member, now=NOW)

    member.refresh_from_db()
    upcoming.refresh_from_db()
    assert member.username == f"deleted-{member.pk}"
    assert member.email == ""
    assert not member.is_active
    assert not member.has_usable_password()
    assert not member.memberships.exists()
    assert upcoming.status == BookingStatus.CANCELLED


@pytest.mark.django_db
def test_past_bookings_are_kept(member: User, make_session: MakeSession) -> None:
    past_session = make_session(
        starts_at=NOW - timedelta(days=10),
        ends_at=NOW - timedelta(days=10) + timedelta(hours=1),
        booking_opens_at=NOW - timedelta(days=20),
    )
    past = Booking.objects.create(
        session=past_session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )

    delete_account(user=member, now=NOW)

    past.refresh_from_db()
    assert past.status == BookingStatus.CONFIRMED
    assert past.member_id == member.pk


# Test goes through the real endpoints and proves:
# both doors are closed, the current access token and the refresh token.
@pytest.mark.django_db
def test_deleted_account_cannot_use_or_refresh_tokens(django_user_model: Any) -> None:
    django_user_model.objects.create_user("leaver", password=PASSWORD)
    client = APIClient()
    tokens = client.post(
        "/v1/auth/token", {"username": "leaver", "password": PASSWORD}, format="json"
    ).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    assert client.delete("/v1/me").status_code == 204
    assert client.get("/v1/bookings/999").status_code == 401  # access token refused
    refresh = client.post("/v1/auth/token/refresh", {"refresh": tokens["refresh"]}, format="json")
    assert refresh.status_code == 401


@pytest.mark.django_db
def test_deleted_account_cannot_log_in_again(django_user_model: Any) -> None:
    django_user_model.objects.create_user("leaver", password=PASSWORD)
    client = APIClient()
    tokens = client.post(
        "/v1/auth/token", {"username": "leaver", "password": PASSWORD}, format="json"
    ).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert client.delete("/v1/me").status_code == 204

    response = APIClient().post(
        "/v1/auth/token", {"username": "leaver", "password": PASSWORD}, format="json"
    )

    assert response.status_code == 401
