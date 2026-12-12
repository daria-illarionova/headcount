"""JWT login, use, rotation and revocation through the real endpoints."""

from typing import Any

import pytest
from rest_framework.response import Response
from rest_framework.test import APIClient

from accounts.models import User

PASSWORD = "tangerine kayak harbour"


@pytest.fixture
def account(django_user_model: Any) -> User:
    user: User = django_user_model.objects.create_user("tokenuser", password=PASSWORD)
    return user


def obtain(client: APIClient, password: str = PASSWORD) -> Response:
    return client.post(
        "/v1/auth/token", {"username": "tokenuser", "password": password}, format="json"
    )


@pytest.mark.django_db
def test_login_returns_access_and_refresh_tokens(account: User) -> None:
    response = obtain(APIClient())

    assert response.status_code == 200
    assert set(response.data) == {"access", "refresh"}


@pytest.mark.django_db
def test_wrong_password_is_401(account: User) -> None:
    assert obtain(APIClient(), password="wrong password").status_code == 401


@pytest.mark.django_db
def test_access_token_authenticates(account: User) -> None:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {obtain(client).data['access']}")

    assert client.get("/v1/bookings/999").status_code == 404


@pytest.mark.django_db
def test_tampered_token_is_401(account: User) -> None:
    access = obtain(APIClient()).data["access"]
    tampered = access[:-2] + ("BB" if access.endswith("AA") else "AA")
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tampered}")

    assert client.get("/v1/bookings/999").status_code == 401


@pytest.mark.django_db
def test_missing_token_gets_a_bearer_challenge() -> None:
    response = APIClient().get("/v1/bookings/999")

    assert response.status_code == 401
    assert response["WWW-Authenticate"].startswith("Bearer")


@pytest.mark.django_db
def test_refresh_rotates_and_revoke_blocks_reuse(account: User) -> None:
    client = APIClient()
    first = obtain(client).data

    rotated = client.post("/v1/auth/token/refresh", {"refresh": first["refresh"]}, format="json")
    assert rotated.status_code == 200
    assert rotated.data["refresh"] != first["refresh"]

    reused = client.post("/v1/auth/token/refresh", {"refresh": first["refresh"]}, format="json")
    assert reused.status_code == 401

    revoked = client.post(
        "/v1/auth/token/revoke", {"refresh": rotated.data["refresh"]}, format="json"
    )
    assert revoked.status_code == 200

    after = client.post(
        "/v1/auth/token/refresh", {"refresh": rotated.data["refresh"]}, format="json"
    )
    assert after.status_code == 401


@pytest.mark.django_db
def test_refresh_token_cannot_be_used_as_an_access_token(account: User) -> None:
    refresh = obtain(APIClient()).data["refresh"]
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh}")

    response = client.get("/v1/bookings/999")

    # Optional: print(response.data), to see why it was refused
    # print(response.data)
    assert response.status_code == 401
