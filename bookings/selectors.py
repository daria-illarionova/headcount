"""Read queries on booking data. Other apps call these instead of querying Booking directly."""

from django.db.models import Q, QuerySet, Sum
from django.db.models.functions import Coalesce

from bookings.models import ACTIVE_STATUSES, Booking
from scheduling.models import Session


def spots_taken(session: Session) -> int:
    """Spots held by active bookings for one session."""
    result = Booking.objects.filter(session=session, status__in=ACTIVE_STATUSES).aggregate(
        total=Coalesce(Sum("spots_held"), 0)
    )
    return int(result["total"])


def with_spots_taken(sessions: QuerySet[Session]) -> QuerySet[Session]:
    """Adds `spots_taken_total` to every session in one query (avoids N+1)."""
    return sessions.annotate(
        spots_taken_total=Coalesce(
            Sum("bookings__spots_held", filter=Q(bookings__status__in=ACTIVE_STATUSES)), 0
        )
    )
