"""Login and booking endpoints refuse bursts with 429 (Part 7)."""

from typing import Any

import pytest
from rest_framework.test import APIClient

PASSWORD = "tangerine kayak harbour"


@pytest.mark.django_db
def test_sixth_login_attempt_in_a_minute_is_throttled(django_user_model: Any) -> None:
    django_user_model.objects.create_user("target", password=PASSWORD)
    client = APIClient()
    guess = {"username": "target", "password": "wrong guess"}

    for _ in range(5):
        assert client.post("/v1/auth/token", guess, format="json").status_code == 401

    response = client.post("/v1/auth/token", guess, format="json")

    assert response.status_code == 429
    assert response.data["code"] == "throttled"
    assert "Retry-After" in response


@pytest.mark.django_db
def test_booking_actions_are_rate_limited(api_client: APIClient) -> None:
    for _ in range(30):
        assert api_client.post("/v1/bookings/999/cancel", {}, format="json").status_code == 404

    assert api_client.post("/v1/bookings/999/cancel", {}, format="json").status_code == 429
