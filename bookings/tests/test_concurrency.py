"""Two members race for the last spot. Exactly one may win."""

import threading
from collections.abc import Callable

import pytest
from django.db import connection

from accounts.models import User
from bookings import services
from bookings.models import Booking
from common.exceptions import Conflict
from conftest import NOW, FakeNotifier
from scheduling.models import Session

MakeSession = Callable[..., Session]


@pytest.mark.django_db(transaction=True)
def test_last_spot_cannot_be_double_booked(
    make_session: MakeSession,
    member: User,
    other_member: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = make_session(capacity=1)
    barrier = threading.Barrier(2, timeout=1)
    real_spots_taken = services.spots_taken

    def spots_taken_then_wait(s: Session) -> int:
        taken = real_spots_taken(s)
        try:
            barrier.wait()  # hold both requests here: after reading, before writing
        except threading.BrokenBarrierError:
            pass  # the other request is blocked on the lock, so carry on alone
        return taken

    monkeypatch.setattr(services, "spots_taken", spots_taken_then_wait)

    results: list[str] = []

    def book(user: User) -> None:
        try:
            services.create_booking(
                session_id=session.pk,
                member=user,
                partner_id=None,
                now=NOW,
                notifier=FakeNotifier(),
            )
            results.append("booked")
        except Conflict as exc:
            results.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=book, args=(user,)) for user in (member, other_member)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["booked", "session_full"]
    assert Booking.objects.filter(session=session).count() == 1
