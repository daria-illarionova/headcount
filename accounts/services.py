"""Account lifecycle. Deleting an account deactivates and anonymizes it (ADR 0009)."""

from datetime import datetime

from django.db import transaction
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from accounts.models import User
from bookings.services import cancel_future_bookings_for
from clubs.models import Membership


@transaction.atomic
def delete_account(*, user: User, now: datetime) -> None:
    cancel_future_bookings_for(user=user, now=now)  # free spots for others first
    Membership.objects.filter(user=user).delete()  # no role in any club
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)  # no more refreshes

    user.username = f"deleted-{user.pk}"
    user.email = ""
    user.first_name = ""
    user.last_name = ""
    user.set_unusable_password()
    user.is_active = False
    user.save()
