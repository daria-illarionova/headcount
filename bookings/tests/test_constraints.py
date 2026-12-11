"""The database is the last line of defence: these bypass services on purpose."""

from collections.abc import Callable
from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from accounts.models import User
from bookings.models import Booking, BookingStatus
from scheduling.models import Session

MakeSession = Callable[..., Session]


@pytest.mark.django_db
def test_second_active_booking_is_rejected(make_session: MakeSession, member: User) -> None:
    session = make_session()
    Booking.objects.create(
        session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(
            session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
        )


@pytest.mark.django_db
def test_rebooking_after_cancel_is_allowed(make_session: MakeSession, member: User) -> None:
    session = make_session()
    Booking.objects.create(
        session=session,
        member=member,
        status=BookingStatus.CANCELLED,
        spots_held=1,
        cancelled_at=session.starts_at,
    )

    Booking.objects.create(
        session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )


@pytest.mark.django_db
def test_solo_booking_cannot_hold_two_spots(make_session: MakeSession, member: User) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(
            session=make_session(), member=member, status=BookingStatus.CONFIRMED, spots_held=2
        )


@pytest.mark.django_db
def test_cancelled_booking_needs_cancelled_at(make_session: MakeSession, member: User) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(
            session=make_session(), member=member, status=BookingStatus.CANCELLED, spots_held=1
        )


@pytest.mark.django_db
def test_deleting_a_member_with_bookings_is_refused(
    make_session: MakeSession, member: User
) -> None:
    Booking.objects.create(
        session=make_session(), member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )

    with pytest.raises(ProtectedError):
        member.delete()


@pytest.mark.django_db
def test_deleting_a_partner_is_refused(
    make_session: MakeSession, member: User, other_member: User
) -> None:
    session = make_session()
    Booking.objects.create(
        session=session,
        member=member,
        partner=other_member,
        status=BookingStatus.PENDING_PARTNER,
        spots_held=2,
        partner_confirm_by=session.starts_at - timedelta(hours=1),
    )

    with pytest.raises(ProtectedError):
        other_member.delete()


@pytest.mark.django_db
def test_pending_booking_needs_a_deadline(
    make_session: MakeSession, member: User, other_member: User
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(
            session=make_session(),
            member=member,
            partner=other_member,
            status=BookingStatus.PENDING_PARTNER,
            spots_held=2,
        )


@pytest.mark.django_db
def test_solo_booking_cannot_expire(make_session: MakeSession, member: User) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(
            session=make_session(), member=member, status=BookingStatus.EXPIRED, spots_held=1
        )
