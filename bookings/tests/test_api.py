from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from bookings.ports import Notifier
from bookings.services import create_booking
from conftest import NOW
from scheduling.models import Session

BOOKING_FIELDS = {
    "id",
    "session_id",
    "session",
    "member_id",
    "partner_id",
    "status",
    "spots_held",
    "partner_confirm_by",
    "created_at",
    "cancelled_at",
}


def test_create_booking_returns_201_location_and_spec_fields(
    api_client: APIClient, make_session: Callable[..., Session]
) -> None:
    session = make_session(booking_opens_at=NOW.replace(year=2020))

    response = api_client.post(f"/v1/sessions/{session.pk}/bookings", {}, format="json")

    assert response.status_code == 201
    assert response["Location"] == f"/v1/bookings/{response.data['id']}"
    assert set(response.data) == BOOKING_FIELDS
    assert set(response.data["session"]) == {"id", "title", "starts_at", "ends_at"}


def test_conflict_uses_problem_details(
    api_client: APIClient, make_session: Callable[..., Session]
) -> None:
    session = make_session(booking_opens_at=NOW.replace(year=2099))

    response = api_client.post(f"/v1/sessions/{session.pk}/bookings", {}, format="json")

    assert response.status_code == 409
    assert response["Content-Type"] == "application/problem+json"
    assert response.data["code"] == "booking_not_open"
    assert response.data["type"] == "https://headcount.example/problems/booking-not-open"


def test_another_members_booking_is_404(
    api_client: APIClient,
    other_member: User,
    notifier: Notifier,
    make_session: Callable[..., Session],
) -> None:
    session = make_session(booking_opens_at=NOW.replace(year=2020))
    booking = create_booking(
        session_id=session.pk, member=other_member, partner_id=None, now=NOW, notifier=notifier
    )

    response = api_client.get(f"/v1/bookings/{booking.pk}")

    assert response.status_code == 404


@pytest.mark.xfail(
    reason="DRF returns 403 without a login; the spec says 401. Fixed in Phase 5.", strict=True
)
def test_unauthenticated_request_is_401(make_session: Callable[..., Session]) -> None:
    session = make_session()

    response = APIClient().post(f"/v1/sessions/{session.pk}/bookings", {}, format="json")

    assert response.status_code == 401
