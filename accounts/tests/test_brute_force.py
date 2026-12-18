"""Attacks on the login endpoint, from the Phase 5 mastery check."""

import pytest
from rest_framework.test import APIClient

LOGIN_URL = "/v1/auth/token"
WRONG = {"username": "alex", "password": "not-the-password"}

pytestmark = pytest.mark.django_db


def test_spoofed_forwarded_for_does_not_reset_the_login_limit() -> None:
    client = APIClient()

    statuses = [
        client.post(
            LOGIN_URL, WRONG, format="json", HTTP_X_FORWARDED_FOR=f"203.0.113.{i}"
        ).status_code
        for i in range(6)
    ]

    assert statuses == [401] * 5 + [429]


def test_many_addresses_cannot_keep_guessing_one_username() -> None:
    client = APIClient()

    statuses = [
        client.post(LOGIN_URL, WRONG, format="json", REMOTE_ADDR=f"198.51.100.{i}").status_code
        for i in range(11)
    ]

    assert statuses == [401] * 10 + [429]


def test_the_username_limit_does_not_block_other_users() -> None:
    client = APIClient()
    for i in range(10):
        client.post(LOGIN_URL, WRONG, format="json", REMOTE_ADDR=f"198.51.100.{i}")

    response = client.post(
        LOGIN_URL,
        {"username": "sam", "password": "wrong"},
        format="json",
        REMOTE_ADDR="198.51.100.99",
    )

    assert response.status_code == 401
