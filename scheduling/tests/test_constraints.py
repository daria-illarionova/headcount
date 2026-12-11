from collections.abc import Callable

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from clubs.models import Club
from scheduling.models import Session

MakeSession = Callable[..., Session]


@pytest.mark.django_db
def test_unknown_activity_type_is_rejected(make_session: MakeSession) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        make_session(activity_type="yoga")


@pytest.mark.django_db
def test_deleting_a_club_with_sessions_is_refused(make_session: MakeSession, club: Club) -> None:
    make_session()

    with pytest.raises(ProtectedError):
        club.delete()
