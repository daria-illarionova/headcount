from collections.abc import Callable

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import BookingStatus
from bookings.ports import Notifier
from bookings.services import create_booking
from conftest import NOW
from scheduling.models import ActivityType, Session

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
    session = make_session(
        booking_opens_at=NOW.replace(year=2099),
        starts_at=NOW.replace(year=2100),
        ends_at=NOW.replace(year=2100, hour=13),
    )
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


def test_confirm_returns_200_with_booking(
    api_client: APIClient,
    member: User,
    other_member: User,
    notifier: Notifier,
    make_session: Callable[..., Session],
) -> None:
    # 1. Arrange: other_member invites member; api_client is authenticated as member
    session = make_session(
        activity_type=ActivityType.TENNIS_DOUBLES,
        booking_opens_at=NOW.replace(year=2020),
    )
    booking = create_booking(
        session_id=session.pk,
        member=other_member,
        partner_id=member.pk,
        now=timezone.now(),  # the view checks the deadline against the real clock
        notifier=notifier,
    )

    # 2. Act: member (authenticated on api_client) sends POST to confirm
    response = api_client.post(f"/v1/bookings/{booking.pk}/confirm", {}, format="json")

    # 3. Assert: HTTP 200 and serialized booking returned
    assert response.status_code == 200
    assert set(response.data) == BOOKING_FIELDS
    assert response.data["id"] == booking.pk
    assert response.data["status"] == BookingStatus.CONFIRMED


def test_confirm_by_stranger_returns_404_problem(
    api_client: APIClient,
    member: User,
    other_member: User,
    notifier: Notifier,
    make_session: Callable[..., Session],
    django_user_model: type[User],
) -> None:
    # 1. Arrange: member creates a pending pair booking inviting other_member
    session = make_session(
        activity_type=ActivityType.TENNIS_DOUBLES,
        booking_opens_at=NOW.replace(year=2020),
    )
    booking = create_booking(
        session_id=session.pk,
        member=member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )

    stranger = django_user_model.objects.create_user(username="jo", password="pw")
    api_client.force_authenticate(user=stranger)

    # 2. Act: stranger attempts to confirm other_member's booking
    response = api_client.post(f"/v1/bookings/{booking.pk}/confirm", {}, format="json")

    # 3. Assert: HTTP 404 Problem Details response
    assert response.status_code == 404
    assert response["Content-Type"] == "application/problem+json"
    assert response.data["code"] == "not_found"


def test_confirm_after_deadline_returns_410_problem(
    api_client: APIClient,
    member: User,
    other_member: User,
    notifier: Notifier,
    make_session: Callable[..., Session],
) -> None:
    # 1. Arrange: other_member creates a pending pair booking inviting member
    session = make_session(
        activity_type=ActivityType.TENNIS_DOUBLES,
        booking_opens_at=NOW.replace(year=2020),
    )
    booking = create_booking(
        session_id=session.pk,
        member=other_member,
        partner_id=member.pk,
        now=NOW,
        notifier=notifier,
    )

    # Set the confirmation deadline in the past so the view sees it as expired
    booking.partner_confirm_by = NOW.replace(year=2020)
    booking.save(update_fields=["partner_confirm_by"])

    # 2. Act: member (authenticated on api_client) attempts to confirm after deadline
    response = api_client.post(f"/v1/bookings/{booking.pk}/confirm", {}, format="json")

    # 3. Assert: HTTP 410 Problem Details response
    assert response.status_code == 410
    assert response["Content-Type"] == "application/problem+json"
    assert response.data["code"] == "confirm_window_closed"
