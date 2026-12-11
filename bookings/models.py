from django.conf import settings
from django.db import models
from django.db.models import F, Q

from scheduling.models import Session


class BookingStatus(models.TextChoices):
    PENDING_PARTNER = "pending_partner"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


# The statuses that hold spots. Cancelled and expired bookings don't.
ACTIVE_STATUSES = (BookingStatus.PENDING_PARTNER, BookingStatus.CONFIRMED)


class Booking(models.Model):
    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="bookings")
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings"
    )
    # Pair bookings only; PROTECT because a pair booking can't lose its partner (ADR review).
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="partner_bookings",
    )

    status = models.CharField(max_length=20, choices=BookingStatus.choices)
    spots_held = models.PositiveSmallIntegerField()
    partner_confirm_by = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = (
            models.CheckConstraint(
                condition=Q(status__in=BookingStatus.values),
                name="booking_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(partner__isnull=True, spots_held=1) | Q(partner__isnull=False, spots_held=2)
                ),
                name="booking_spots_match_partner",
            ),
            models.CheckConstraint(
                condition=~Q(partner=F("member")),
                name="booking_partner_not_member",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=BookingStatus.CANCELLED, cancelled_at__isnull=False)
                    | (~Q(status=BookingStatus.CANCELLED) & Q(cancelled_at__isnull=True))
                ),
                name="booking_cancelled_at_iff_cancelled",
            ),
            # If it's pending, then it must have a deadline
            models.CheckConstraint(
                condition=~Q(status=BookingStatus.PENDING_PARTNER)
                | Q(partner_confirm_by__isnull=False),
                name="booking_pending_has_deadline",
            ),
            # If it's expired, it must be a pair booking
            models.CheckConstraint(
                condition=~Q(status=BookingStatus.EXPIRED) | Q(partner__isnull=False),
                name="booking_expired_is_pair",
            ),
            models.UniqueConstraint(
                fields=("session", "member"),
                condition=Q(status__in=ACTIVE_STATUSES),
                name="booking_one_active_per_member",
            ),
        )
        indexes = (
            models.Index(
                fields=["session"],
                include=["spots_held"],
                condition=Q(status__in=ACTIVE_STATUSES),
                name="booking_active_spots_idx",
            ),
        )

    def __str__(self) -> str:
        return f"Booking {self.pk} ({self.status})"
