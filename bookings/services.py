from datetime import datetime, timedelta

from django.db import transaction

from accounts.models import User
from bookings.models import ACTIVE_STATUSES, Booking, BookingStatus
from bookings.ports import Notifier
from bookings.selectors import spots_taken
from common.exceptions import Conflict, Invalid, NotFound
from scheduling.models import Session

# Register Headcount's business rules.


PARTNER_CONFIRM_WINDOW = timedelta(hours=2)


''' Moved booking reads into selectors
def spots_taken(session: Session) -> int:
    """Spots held by active bookings."""
    total = session.bookings.filter(status__in=ACTIVE_STATUSES).aggregate(total=Sum("spots_held"))
    return total["total"] or 0
'''


@transaction.atomic
def create_booking(
    *, session_id: int, member: User, partner_id: int | None, now: datetime, notifier: Notifier
) -> Booking:
    # Protection - select_for_update() Locks the session row while booking.
    session = Session.objects.select_for_update().filter(pk=session_id).first()
    if session is None:
        raise NotFound(detail=f"Session {session_id} does not exist.")

    if now < session.booking_opens_at:
        raise Conflict(
            "booking_not_open",
            f"Booking for session {session.pk} opens at {session.booking_opens_at.isoformat()}.",
        )

    if session.bookings.filter(member=member, status__in=ACTIVE_STATUSES).exists():
        raise Conflict("already_booked", f"You already have a booking for session {session.pk}.")

    partner = None
    if partner_id is not None:
        if partner_id == member.pk:
            raise Invalid(detail="You can't be your own partner.")
        partner = User.objects.filter(pk=partner_id).first()
        if partner is None:
            raise Invalid(detail=f"partner_id {partner_id} does not match a member.")

    spots_needed = 2 if partner else 1
    if spots_taken(session) + spots_needed > session.capacity:
        raise Conflict("session_full", f"Session {session.pk} has no room for {spots_needed}.")

    if partner:
        booking = Booking.objects.create(
            session=session,
            member=member,
            partner=partner,
            status=BookingStatus.PENDING_PARTNER,
            spots_held=2,
            partner_confirm_by=now + PARTNER_CONFIRM_WINDOW,
        )
        transaction.on_commit(lambda: notifier.partner_invited(booking))
        return booking

    return Booking.objects.create(
        session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )


""" Added notifier for Bookings Port
    if partner:
        return Booking.objects.create(
            session=session,
            member=member,
            partner=partner,
            status=BookingStatus.PENDING_PARTNER,
            spots_held=2,
            partner_confirm_by=now + PARTNER_CONFIRM_WINDOW,
        )
    return Booking.objects.create(
        session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )
"""


@transaction.atomic
def cancel_booking(*, booking_id: int, member: User, now: datetime) -> Booking:
    booking = (
        Booking.objects.select_for_update()
        .select_related("session")
        .filter(pk=booking_id, member=member)
        .first()
    )
    if booking is None:
        raise NotFound(detail=f"Booking {booking_id} does not exist.")

    if booking.status == BookingStatus.CANCELLED:
        return booking

    if now >= booking.session.starts_at:
        raise Conflict("session_started", f"Session {booking.session.pk} has already started.")

    booking.status = BookingStatus.CANCELLED
    booking.cancelled_at = now
    booking.save(update_fields=["status", "cancelled_at"])
    # TODO(waitlist): offer the freed spots to the next member in line.
    return booking
