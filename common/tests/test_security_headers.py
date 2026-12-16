from typing import Any

from rest_framework.test import APIClient


def test_every_response_carries_security_headers(db: None) -> None:
    response = APIClient().get("/v1/bookings/999")  # even an error response

    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "same-origin"


def test_cors_allows_only_listed_origins(settings: Any, db: None) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://headcount-demo.example"]
    client = APIClient()

    allowed = client.options(
        "/v1/bookings/999",
        HTTP_ORIGIN="https://headcount-demo.example",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
    )
    blocked = client.options(
        "/v1/bookings/999",
        HTTP_ORIGIN="https://evil.example",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
    )

    assert allowed["Access-Control-Allow-Origin"] == "https://headcount-demo.example"
    assert "Access-Control-Allow-Origin" not in blocked
