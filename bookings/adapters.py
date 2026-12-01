"""Adapters: concrete implementations of the ports in bookings/ports.py."""

import logging

from bookings.models import Booking
from bookings.ports import Notifier

logger = logging.getLogger(__name__)


class LoggingNotifier:
    """Development adapter: writes each notification to the log instead of sending it."""

    def partner_invited(self, booking: Booking) -> None:
        logger.info(
            "notify partner_invited booking=%s partner=%s confirm_by=%s",
            booking.pk,
            booking.partner_id,
            booking.partner_confirm_by,
        )

    def booking_confirmed(self, booking: Booking) -> None:
        logger.info(
            "notify booking_confirmed booking=%s member=%s",
            booking.pk,
            booking.member_id,
        )


def get_notifier() -> Notifier:
    """The one place that picks the adapter. Phase 8 swaps in real email here."""
    return LoggingNotifier()
