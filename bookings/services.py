import logging
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Q

from accounts.models import User
from bookings.models import ACTIVE_STATUSES, Booking, BookingStatus
from bookings.ports import Notifier
from bookings.selectors import spots_taken
from clubs.selectors import is_member
from common.exceptions import Conflict, Gone, Invalid, NotFound
from scheduling.models import Session

logger = logging.getLogger(__name__)

# Register Headcount's business rules.


PARTNER_CONFIRM_WINDOW = timedelta(hours=2)


@transaction.atomic
def create_booking(
    *, session_id: int, member: User, partner_id: int | None, now: datetime, notifier: Notifier
) -> Booking:
    # Protection: select_for_update() Locks the session row while booking.
    session = Session.objects.select_for_update().filter(pk=session_id).first()
    if session is None:
        raise NotFound(detail=f"Session {session_id} does not exist.")

    # Tenant isolation (ADR 0009): a session in a club you don't belong to doesn't exist for you.
    if not is_member(member, session.club_id):
        # Logging
        logger.info(
            "booking rejected: session=%s member=%s reason=%s",
            session_id,
            member.pk,
            "not_a_member",
        )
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

        # Tenant isolation (ADR 0009): a partner must belong to the session's club
        if not is_member(partner, session.club_id):
            raise Invalid(detail=f"partner_id {partner_id} is not a member of this club.")

    spots_needed = 2 if partner else 1
    if spots_taken(session) + spots_needed > session.capacity:
        raise Conflict("session_full", f"Session {session.pk} has no room for {spots_needed}.")

    # Logging
    if partner:
        booking = Booking.objects.create(
            session=session,
            member=member,
            partner=partner,
            status=BookingStatus.PENDING_PARTNER,
            spots_held=2,
            partner_confirm_by=now + PARTNER_CONFIRM_WINDOW,
        )
        # Added notifier for Bookings Port
        transaction.on_commit(lambda: notifier.partner_invited(booking))
    else:
        booking = Booking.objects.create(
            session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
        )

    logger.info(
        "booking created: booking=%s session=%s member=%s status=%s",
        booking.pk,
        session_id,
        member.pk,
        booking.status,
    )
    return booking


"""    if partner:
        booking = Booking.objects.create(
            session=session,
            member=member,
            partner=partner,
            status=BookingStatus.PENDING_PARTNER,
            spots_held=2,
            partner_confirm_by=now + PARTNER_CONFIRM_WINDOW,
        )
        # Added notifier for Bookings Port
        transaction.on_commit(lambda: notifier.partner_invited(booking))
        return booking

    return Booking.objects.create(
        session=session, member=member, status=BookingStatus.CONFIRMED, spots_held=1
    )"""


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


@transaction.atomic
def confirm_booking(
    *, booking_id: int, partner: User, now: datetime, notifier: Notifier
) -> Booking:
    # Rule 1: only the invited partner can see this action (ADR 0001).

    # found = …filter(…).first() (no lock)
    # # Finds the booking and checks the caller is its partner, just to learn the session_id.
    # Not locking yet keeps the lock order correct.
    found = Booking.objects.filter(pk=booking_id, partner=partner).first()
    if found is None:
        raise NotFound(detail=f"Booking {booking_id} does not exist.")

    # Lock order (ADR 0007): the session row first, then the booking.
    # Confirmations for one session now run one at a time, so rule 5 can't race.

    # Takes the session lock. A second confirmation/a new booking, for the same session waits here.
    Session.objects.select_for_update().get(pk=found.session_id)

    # Locks the booking and re-reads it. While you were waiting for the session lock,
    # someone might have cancelled it, so rules 2–6 must check fresh data, not found.
    booking = Booking.objects.select_for_update().get(pk=found.pk)

    # Rule 2: idempotent replay. Same answer, no second notification.
    if booking.status == BookingStatus.CONFIRMED:
        return booking

    # Rule 3: only pending bookings can be confirmed.
    if booking.status != BookingStatus.PENDING_PARTNER:
        raise Conflict(
            "booking_not_pending",
            f"Booking {booking.pk} is {booking.status} and can't be confirmed.",
        )

    # Rule 4: the deadline itself counts as closed (>=).
    deadline = booking.partner_confirm_by
    if deadline is not None and now >= deadline:
        raise Gone(
            "confirm_window_closed",
            f"The window to confirm booking {booking.pk} closed at {deadline.isoformat()}.",
        )

    # Rule 5: the partner can't commit to two bookings in one session. Bookings they
    # created count; invitations they haven't accepted (pending, as partner) don't.
    partner_already_booked = (
        Booking.objects.filter(session_id=booking.session_id, status__in=ACTIVE_STATUSES)
        .filter(Q(member=partner) | Q(partner=partner, status=BookingStatus.CONFIRMED))
        .exclude(pk=booking.pk)
        .exists()
    )
    if partner_already_booked:
        raise Conflict(
            "already_booked",
            f"You already have a booking for session {booking.session_id}.",
        )

    # Rule 6: confirm, save only what changed, notify the member after commit.
    booking.status = BookingStatus.CONFIRMED
    booking.save(update_fields=["status"])
    transaction.on_commit(lambda: notifier.booking_confirmed(booking))
    return booking


def cancel_future_bookings_for(*, user: User, now: datetime) -> int:
    """Cancel the user's upcoming active bookings, as member or partner. Returns how many."""
    return Booking.objects.filter(
        Q(member=user) | Q(partner=user),
        status__in=ACTIVE_STATUSES,
        session__starts_at__gt=now,
    ).update(status=BookingStatus.CANCELLED, cancelled_at=now)
