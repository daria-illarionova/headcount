"""One member cannot see or change another member's booking, even in the same club."""

from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from bookings.services import create_booking
from conftest import NOW, FakeNotifier
from scheduling.models import Session

MakeSession = Callable[..., Session]

pytestmark = pytest.mark.django_db


def test_another_member_cannot_read_or_cancel_my_booking(
    member: User, other_member: User, make_session: MakeSession
) -> None:
    booking = create_booking(
        session_id=make_session().pk,
        member=member,
        partner_id=None,
        now=NOW,
        notifier=FakeNotifier(),
    )
    status_before = booking.status
    client = APIClient()
    client.force_authenticate(other_member)
    url = f"/v1/bookings/{booking.pk}"

    assert client.get(url).status_code == 404
    assert client.post(f"{url}/cancel", format="json").status_code == 404

    booking.refresh_from_db()
    assert booking.status == status_before
