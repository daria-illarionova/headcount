"""Ports: what the bookings domain needs from the outside world.

The domain depends on these Protocols. Adapters (bookings/adapters.py) implement them.
"""

from typing import Protocol

from bookings.models import Booking


class Notifier(Protocol):
    def partner_invited(self, booking: Booking) -> None:
        """Tell the partner they must confirm by booking.partner_confirm_by."""
        ...

    def booking_confirmed(self, booking: Booking) -> None:
        """Tell the member their partner confirmed the pair booking."""
        ...
