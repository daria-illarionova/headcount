import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from pytest_django import DjangoCaptureOnCommitCallbacks

from accounts.models import User
from bookings.models import BookingStatus
from bookings.ports import Notifier
from bookings.selectors import spots_taken
from bookings.services import cancel_booking, confirm_booking, create_booking
from clubs.models import Membership, Role
from common.exceptions import Conflict, Gone, Invalid, NotFound
from conftest import NOW, FakeNotifier
from scheduling.models import ActivityType, Session

MakeSession = Callable[..., Session]

# ---- create_booking ----


def test_solo_booking_is_confirmed_and_holds_one_spot(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()

    booking = create_booking(
        session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
    )

    assert booking.status == BookingStatus.CONFIRMED
    assert booking.spots_held == 1
    assert booking.partner_confirm_by is None


def test_partner_booking_is_pending_and_holds_two_spots(
    member: User, other_member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()

    booking = create_booking(
        session_id=session.pk, member=member, partner_id=other_member.pk, now=NOW, notifier=notifier
    )

    assert booking.status == BookingStatus.PENDING_PARTNER
    assert booking.spots_held == 2
    assert booking.partner_confirm_by == NOW + timedelta(hours=2)


def test_booking_before_opening_is_refused(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session(booking_opens_at=NOW + timedelta(hours=1))

    with pytest.raises(Conflict) as exc_info:
        create_booking(
            session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
        )

    assert exc_info.value.code == "booking_not_open"


def test_booking_twice_is_refused(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()
    create_booking(
        session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
    )

    with pytest.raises(Conflict) as exc_info:
        create_booking(
            session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
        )

    assert exc_info.value.code == "already_booked"


def test_full_session_refuses_booking(
    member: User, other_member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session(capacity=1)
    create_booking(
        session_id=session.pk, member=other_member, partner_id=None, now=NOW, notifier=notifier
    )

    with pytest.raises(Conflict) as exc_info:
        create_booking(
            session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
        )

    assert exc_info.value.code == "session_full"


def test_cannot_partner_with_yourself(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()

    with pytest.raises(Invalid):
        create_booking(
            session_id=session.pk, member=member, partner_id=member.pk, now=NOW, notifier=notifier
        )


def test_missing_session_is_not_found(member: User, db: None, notifier: Notifier) -> None:
    with pytest.raises(NotFound):
        create_booking(session_id=999, member=member, partner_id=None, now=NOW, notifier=notifier)


# ---- cancel_booking ----


def test_cancel_sets_status_and_timestamp(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
    )

    cancelled = cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    assert cancelled.status == BookingStatus.CANCELLED
    assert cancelled.cancelled_at == NOW


def test_cancelling_twice_returns_same_booking(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
    )
    first = cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    second = cancel_booking(booking_id=booking.pk, member=member, now=NOW + timedelta(minutes=5))

    assert second.cancelled_at == first.cancelled_at


def test_cannot_cancel_another_members_booking(
    member: User, other_member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()
    booking = create_booking(
        session_id=session.pk, member=other_member, partner_id=None, now=NOW, notifier=notifier
    )

    with pytest.raises(NotFound):
        cancel_booking(booking_id=booking.pk, member=member, now=NOW)


def test_pair_needs_two_free_spots(
    member: User, other_member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session(capacity=2)

    # Solo member books a spot before the pair
    solo_member = User.objects.create_user(username="jo", password="pw")

    # Phase 5: Membership
    Membership.objects.create(club=session.club, user=solo_member, role=Role.MEMBER)

    solo_booking = create_booking(
        session_id=session.pk, member=solo_member, partner_id=None, now=NOW, notifier=notifier
    )

    assert solo_booking.status == BookingStatus.CONFIRMED
    assert solo_booking.spots_held == 1
    assert solo_booking.partner_confirm_by is None

    # Pair booking fails because only 1 spot remains
    # Note: passing in other_member, passes in the whole User
    # partner_id expects an ID (a number) so you must pass in other_member.pk
    with pytest.raises(Conflict) as exc_info:
        create_booking(
            session_id=session.pk,
            member=member,
            partner_id=other_member.pk,
            now=NOW,
            notifier=notifier,
        )

    assert exc_info.value.code == "session_full"


def test_cannot_cancel_after_session_started(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
    )

    # Set the simulated current time to after the session has started
    after_start = session.starts_at + timedelta(minutes=1)

    with pytest.raises(Conflict) as exc_info:
        cancel_booking(booking_id=booking.pk, member=member, now=after_start)
    assert exc_info.value.code == "session_started"


def test_cancelling_frees_the_spot(
    member: User, make_session: MakeSession, notifier: Notifier
) -> None:
    session = make_session()
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
    )

    assert spots_taken(session) == 1

    cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    assert spots_taken(session) == 0


# ---- booking port notification ----


@pytest.mark.django_db
def test_pair_booking_notifies_partner_after_commit(
    make_session: Callable[..., Session],
    member: User,
    other_member: User,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        booking = create_booking(
            session_id=session.pk,
            member=member,
            partner_id=other_member.pk,
            now=NOW,
            notifier=notifier,
        )

    assert len(callbacks) == 1
    assert notifier.sent == [("partner_invited", booking.pk)]


@pytest.mark.django_db
def test_solo_booking_sends_no_notification(
    make_session: Callable[..., Session],
    member: User,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    session = make_session()

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        create_booking(
            session_id=session.pk, member=member, partner_id=None, now=NOW, notifier=notifier
        )

    assert callbacks == []
    assert notifier.sent == []


@pytest.mark.django_db
def test_rejected_booking_sends_no_notification(
    make_session: Callable[..., Session],
    member: User,
    other_member: User,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES, capacity=1)

    with django_capture_on_commit_callbacks(execute=True) as callbacks, pytest.raises(Conflict):
        create_booking(
            session_id=session.pk,
            member=member,
            partner_id=other_member.pk,
            now=NOW,
            notifier=notifier,
        )

    assert callbacks == []
    assert notifier.sent == []


# ---- confirm_booking ----


@pytest.mark.django_db
def test_partner_confirms_pending_booking(
    member: User,
    other_member: User,
    make_session: Callable[..., Session],
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    """Checking that the change was saved"""
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)

    # Member creates booking
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=other_member.pk, now=NOW, notifier=notifier
    )

    # Partner (other_member) confirms pending booking
    confirmed = confirm_booking(
        booking_id=booking.pk, partner=other_member, now=NOW, notifier=notifier
    )

    booking.refresh_from_db()
    assert confirmed.status == BookingStatus.CONFIRMED
    assert booking.status == BookingStatus.CONFIRMED
    assert booking.spots_held == 2


@pytest.mark.django_db
def test_confirm_is_idempotent_when_already_confirmed(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)

    # Member creates booking
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=other_member.pk, now=NOW, notifier=notifier
    )

    # First confirm, not verifying callbacks
    with django_capture_on_commit_callbacks(execute=True):
        first = confirm_booking(
            booking_id=booking.pk,
            partner=other_member,
            now=NOW,
            notifier=notifier,
        )

    # Second confirm with the same input: no error, same state, no extra side effects
    with django_capture_on_commit_callbacks(execute=True) as second_callbacks:
        second = confirm_booking(
            booking_id=booking.pk,
            partner=other_member,
            now=NOW,
            notifier=notifier,
        )

    assert notifier.sent == [("booking_confirmed", booking.pk)]
    assert second.pk == first.pk  # Ensuring second confirm is the first confirm
    assert second.status == BookingStatus.CONFIRMED
    # assert second.confirmed_at == first.confirmed_at  # Ensures timestamp wasn't overwritten
    assert len(second_callbacks) == 0  # Ensure the second confirm produced no callbacks


@pytest.mark.django_db
def test_member_and_stranger_cannot_confirm(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    django_user_model: type[User],
) -> None:
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)
    booking = create_booking(
        session_id=session.pk, member=member, partner_id=other_member.pk, now=NOW, notifier=notifier
    )

    # 1. The booking creator (member) cannot confirm on behalf of the partner
    with (
        django_capture_on_commit_callbacks(execute=True) as member_callbacks,
        pytest.raises(NotFound),
    ):
        confirm_booking(
            booking_id=booking.pk,
            partner=member,
            now=NOW,
            notifier=notifier,
        )

    assert member_callbacks == []
    assert notifier.sent == []

    # 2. A completely unrelated user (stranger) cannot confirm the booking
    stranger = django_user_model.objects.create_user(username="jo", password="pw")
    with (
        django_capture_on_commit_callbacks(execute=True) as stranger_callbacks,
        pytest.raises(NotFound),
    ):
        confirm_booking(
            booking_id=booking.pk,
            partner=stranger,
            now=NOW,
            notifier=notifier,
        )

    assert stranger_callbacks == []
    assert notifier.sent == []


# Status is cancelled or expired → 409 booking_not_pending
@pytest.mark.django_db
def test_cannot_confirm_cancelled_booking(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)
    booking = create_booking(
        session_id=session.pk,
        member=member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )
    cancel_booking(booking_id=booking.pk, member=member, now=NOW)

    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(Conflict) as exc_info,
    ):
        confirm_booking(
            booking_id=booking.pk,
            partner=other_member,
            now=NOW,
            notifier=notifier,
        )

    assert exc_info.value.code == "booking_not_pending"
    assert callbacks == []
    assert notifier.sent == []


@pytest.mark.django_db
def test_cannot_confirm_at_deadline(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)
    booking = create_booking(
        session_id=session.pk,
        member=member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )
    assert booking.partner_confirm_by is not None

    # Pass in the exact deadline now=booking.partner_confirm_by;
    # The boundary itself (now >= partner_confirm_by) must fail
    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(Gone) as exc_info,
    ):
        confirm_booking(
            booking_id=booking.pk,
            partner=other_member,
            now=booking.partner_confirm_by,
            notifier=notifier,
        )

    assert exc_info.value.code == "confirm_window_closed"
    assert callbacks == []
    assert notifier.sent == []


@pytest.mark.django_db
def test_partner_already_booked_in_session_as_member(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    django_user_model: type[User],
) -> None:
    # Case 1: Partner already has an active booking in the session AS A MEMBER
    session_as_member = make_session(activity_type=ActivityType.TENNIS_DOUBLES, capacity=4)
    pending_booking_1 = create_booking(
        session_id=session_as_member.pk,
        member=member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )
    # other_member books solo in the same session before confirming the pair invite
    create_booking(
        session_id=session_as_member.pk,
        member=other_member,
        partner_id=None,
        now=NOW,
        notifier=notifier,
    )

    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks_1,
        pytest.raises(Conflict) as exc_info_1,
    ):
        confirm_booking(
            booking_id=pending_booking_1.pk,
            partner=other_member,
            now=NOW,
            notifier=notifier,
        )

    assert exc_info_1.value.code == "already_booked"
    assert callbacks_1 == []
    assert notifier.sent == []


@pytest.mark.django_db
def test_partner_already_booked_in_session_as_partner(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    django_user_model: type[User],
) -> None:
    # Case 2: Partner already has another active booking in the session AS A PARTNER
    session_as_partner = make_session(activity_type=ActivityType.TENNIS_DOUBLES, capacity=4)
    third_member = django_user_model.objects.create_user(username="jo", password="pw")

    # Phase 5: Membership
    Membership.objects.create(club=session_as_partner.club, user=third_member, role=Role.MEMBER)

    pending_booking_2 = create_booking(
        session_id=session_as_partner.pk,
        member=member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )
    other_pair_booking = create_booking(
        session_id=session_as_partner.pk,
        member=third_member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )
    # other_member confirms third_member's booking first
    confirm_booking(
        booking_id=other_pair_booking.pk,
        partner=other_member,
        now=NOW,
        notifier=notifier,
    )

    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks_2,
        pytest.raises(Conflict) as exc_info_2,
    ):
        confirm_booking(
            booking_id=pending_booking_2.pk,
            partner=other_member,
            now=NOW,
            notifier=notifier,
        )

    assert exc_info_2.value.code == "already_booked"
    assert callbacks_2 == []
    assert notifier.sent == []


@pytest.mark.django_db
def test_confirm_notifies_member_after_commit(
    member: User,
    other_member: User,
    make_session: MakeSession,
    notifier: FakeNotifier,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    """Checking the confirm notifications."""
    session = make_session(activity_type=ActivityType.TENNIS_DOUBLES)
    booking = create_booking(
        session_id=session.pk,
        member=member,
        partner_id=other_member.pk,
        now=NOW,
        notifier=notifier,
    )

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        confirmed = confirm_booking(
            booking_id=booking.pk,
            partner=other_member,
            now=NOW,
            notifier=notifier,
        )

    assert confirmed.status == BookingStatus.CONFIRMED
    assert len(callbacks) == 1
    assert notifier.sent == [("booking_confirmed", booking.pk)]


# ---- Authorization Model: Membership testing ----


@pytest.mark.django_db
def test_non_member_cannot_book(
    make_session: MakeSession, django_user_model: Any, notifier: FakeNotifier
) -> None:
    stranger = django_user_model.objects.create_user("jo")

    with pytest.raises(NotFound):
        create_booking(
            session_id=make_session().pk,
            member=stranger,
            partner_id=None,
            now=NOW,
            notifier=notifier,
        )


@pytest.mark.django_db
def test_partner_must_be_a_club_member(
    make_session: MakeSession, member: User, django_user_model: Any, notifier: FakeNotifier
) -> None:
    outsider = django_user_model.objects.create_user("jo")

    with pytest.raises(Invalid):
        create_booking(
            session_id=make_session(activity_type=ActivityType.TENNIS_DOUBLES).pk,
            member=member,
            partner_id=outsider.pk,
            now=NOW,
            notifier=notifier,
        )


# ---- Logging & SQL Query Logging ----


# Test that the log line is written, using caplog fixture (captures log records).
@pytest.mark.django_db
def test_rejected_booking_is_logged_with_its_reason(
    make_session: MakeSession,
    django_user_model: Any,
    notifier: FakeNotifier,
    caplog: pytest.LogCaptureFixture,
) -> None:
    stranger = django_user_model.objects.create_user("jo")
    session = make_session()

    with caplog.at_level(logging.INFO, logger="bookings.services"), pytest.raises(NotFound):
        create_booking(
            session_id=session.pk, member=stranger, partner_id=None, now=NOW, notifier=notifier
        )

    assert f"session={session.pk} member={stranger.pk} reason=not_a_member" in caplog.text


# Test that checks the "booking created" line includes status= and the booking's id, using caplog.
@pytest.mark.django_db
def test_created_booking_is_logged_with_its_id_and_status(
    make_session: MakeSession,
    member: User,
    notifier: FakeNotifier,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="bookings.services"):
        booking = create_booking(
            session_id=make_session().pk, member=member, partner_id=None, now=NOW, notifier=notifier
        )

    assert f"booking created: booking={booking.pk} " in caplog.text
    assert "status=confirmed" in caplog.text
