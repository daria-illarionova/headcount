from collections.abc import Callable
from datetime import timedelta

import pytest

from accounts.models import User
from bookings.models import BookingStatus
from bookings.services import cancel_booking, create_booking, spots_taken
from common.exceptions import Conflict, Invalid, NotFound
from conftest import NOW
from scheduling.models import Session

MakeSession = Callable[..., Session]


# ---- create_booking ----


def test_solo_booking_is_confirmed_and_holds_one_spot(
    member: User, make_session: MakeSession
) -> None:
    session = make_session()

    booking = create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    assert booking.status == BookingStatus.CONFIRMED
    assert booking.spots_held == 1
    assert booking.partner_confirm_by is None


def test_partner_booking_is_pending_and_holds_two_spots(
    member: User, other_member: User, make_session: MakeSession
) -> None:
    session = make_session()

    booking = create_booking(
        session_id=session.pk, member=member, partner_id=other_member.pk, now=NOW
    )

    assert booking.status == BookingStatus.PENDING_PARTNER
    assert booking.spots_held == 2
    assert booking.partner_confirm_by == NOW + timedelta(hours=2)


def test_booking_before_opening_is_refused(member: User, make_session: MakeSession) -> None:
    session = make_session(booking_opens_at=NOW + timedelta(hours=1))

    with pytest.raises(Conflict) as exc_info:
        create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    assert exc_info.value.code == "booking_not_open"


def test_booking_twice_is_refused(member: User, make_session: MakeSession) -> None:
    session = make_session()
    create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    with pytest.raises(Conflict) as exc_info:
        create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    assert exc_info.value.code == "already_booked"


def test_full_session_refuses_booking(
    member: User, other_member: User, make_session: MakeSession
) -> None:
    session = make_session(capacity=1)
    create_booking(session_id=session.pk, member=other_member, partner_id=None, now=NOW)

    with pytest.raises(Conflict) as exc_info:
        create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    assert exc_info.value.code == "session_full"


def test_cannot_partner_with_yourself(member: User, make_session: MakeSession) -> None:
    session = make_session()

    with pytest.raises(Invalid):
        create_booking(session_id=session.pk, member=member, partner_id=member.pk, now=NOW)


def test_missing_session_is_not_found(member: User, db: None) -> None:
    with pytest.raises(NotFound):
        create_booking(session_id=999, member=member, partner_id=None, now=NOW)


# ---- cancel_booking ----


def test_cancel_sets_status_and_timestamp(member: User, make_session: MakeSession) -> None:
    session = make_session()
    booking = create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    cancelled = cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    assert cancelled.status == BookingStatus.CANCELLED
    assert cancelled.cancelled_at == NOW


def test_cancelling_twice_returns_same_booking(member: User, make_session: MakeSession) -> None:
    session = make_session()
    booking = create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)
    first = cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    second = cancel_booking(booking_id=booking.pk, member=member, now=NOW + timedelta(minutes=5))

    assert second.cancelled_at == first.cancelled_at


def test_cannot_cancel_another_members_booking(
    member: User, other_member: User, make_session: MakeSession
) -> None:
    session = make_session()
    booking = create_booking(session_id=session.pk, member=other_member, partner_id=None, now=NOW)

    with pytest.raises(NotFound):
        cancel_booking(booking_id=booking.pk, member=member, now=NOW)


def test_pair_needs_two_free_spots(
    member: User, other_member: User, make_session: MakeSession
) -> None:
    session = make_session(capacity=2)

    # Solo member books a spot before the pair
    solo_member = User.objects.create_user(username="jo", password="pw")
    solo_booking = create_booking(
        session_id=session.pk, member=solo_member, partner_id=None, now=NOW
    )

    assert solo_booking.status == BookingStatus.CONFIRMED
    assert solo_booking.spots_held == 1
    assert solo_booking.partner_confirm_by is None

    # Pair booking fails because only 1 spot remains
    # Note: passing in other_member, passes in the whole User
    # partner_id expects an ID (a number) so you must pass in other_member.pk
    with pytest.raises(Conflict) as exc_info:
        create_booking(session_id=session.pk, member=member, partner_id=other_member.pk, now=NOW)

    assert exc_info.value.code == "session_full"


def test_cannot_cancel_after_session_started(member: User, make_session: MakeSession) -> None:
    session = make_session()
    booking = create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    # Set the simulated current time to after the session has started
    after_start = session.starts_at + timedelta(minutes=1)

    with pytest.raises(Conflict) as exc_info:
        cancel_booking(booking_id=booking.pk, member=member, now=after_start)
    assert exc_info.value.code == "session_started"


def test_cancelling_frees_the_spot(member: User, make_session: MakeSession) -> None:
    session = make_session()
    booking = create_booking(session_id=session.pk, member=member, partner_id=None, now=NOW)

    assert spots_taken(session) == 1

    cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    assert spots_taken(session) == 0
