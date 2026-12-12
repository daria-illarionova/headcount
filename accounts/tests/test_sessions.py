"""Session (cookie) authentication must enforce CSRF on unsafe requests."""

import pytest
from rest_framework.test import APIClient

from accounts.models import User


@pytest.mark.django_db
def test_session_reads_work_without_a_csrf_token(member: User) -> None:
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(member)

    response = client.get("/v1/bookings/999")

    assert response.status_code == 404  # authenticated by the session cookie


@pytest.mark.django_db
def test_session_writes_need_a_csrf_token(member: User) -> None:
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(member)

    response = client.post("/v1/bookings/999/cancel", {}, format="json")

    assert response.status_code == 403
    assert "CSRF" in str(response.data["detail"])
