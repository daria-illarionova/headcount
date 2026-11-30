from django.conf import settings
from django.db import models

from scheduling.models import Session


class BookingStatus(models.TextChoices):
    PENDING_PARTNER = "pending_partner"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


# The statuses that hold spots. Cancelled and expired bookings don't.
ACTIVE_STATUSES = (BookingStatus.PENDING_PARTNER, BookingStatus.CONFIRMED)


class Booking(models.Model):
    session = models.ForeignKey(
        Session, on_delete=models.CASCADE, related_name="bookings"
    )
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings"
    )
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,  # If the partner's account is deleted, keep the booking, with partner emptied
        related_name="partner_bookings",
    )
    status = models.CharField(max_length=20, choices=BookingStatus.choices)
    spots_held = models.PositiveSmallIntegerField()
    partner_confirm_by = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at", "id")

    def __str__(self) -> str:
        return f"Booking {self.pk} ({self.status})"
