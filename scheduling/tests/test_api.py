from collections.abc import Callable
from datetime import timedelta
from typing import Any

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from bookings.ports import Notifier
from bookings.services import create_booking
from clubs.models import Club, Membership, Role
from conftest import NOW
from scheduling.models import ActivityType, Session

MakeSession = Callable[..., Session]

SESSION_FIELDS = {
    "id",
    "club_id",
    "activity_type",
    "title",
    "starts_at",
    "ends_at",
    "capacity",
    "spots_left",
    "requires_partner",
    "booking_opens_at",
    "created_at",
}


def sessions_url(club: Club) -> str:
    return f"/v1/clubs/{club.pk}/sessions"


def session_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "activity_type": "run_club",
        "title": "Sunday 5K",
        "starts_at": "2026-12-06T14:00:00Z",
        "ends_at": "2026-12-06T15:00:00Z",
        "capacity": 8,
        "booking_opens_at": "2026-12-03T13:00:00Z",
    }
    payload.update(overrides)
    return payload


def make_days(make_session: MakeSession, *days: int, **overrides: Any) -> list[Session]:
    return [
        make_session(
            starts_at=NOW + timedelta(days=day),
            ends_at=NOW + timedelta(days=day, hours=1),
            **overrides,
        )
        for day in days
    ]


# ---- List envelope and Pagination ----
def test_list_uses_envelope_and_spec_fields(
    api_client: APIClient, club: Club, make_session: MakeSession
) -> None:
    make_session()

    response = api_client.get(sessions_url(club))

    assert response.status_code == 200
    assert set(response.data) == {"data", "has_more", "next_cursor"}
    assert set(response.data["data"][0]) == SESSION_FIELDS


def test_cursor_pagination_walks_every_session_once(
    api_client: APIClient, club: Club, make_session: MakeSession
) -> None:
    make_days(make_session, 1, 2, 3)

    first = api_client.get(sessions_url(club), {"limit": 2})
    second = api_client.get(sessions_url(club), {"limit": 2, "cursor": first.data["next_cursor"]})

    assert len(first.data["data"]) == 2
    assert first.data["has_more"] is True
    assert len(second.data["data"]) == 1
    assert second.data["has_more"] is False
    assert second.data["next_cursor"] is None
    ids = [s["id"] for s in first.data["data"] + second.data["data"]]
    assert len(set(ids)) == 3


def test_sort_descending(api_client: APIClient, club: Club, make_session: MakeSession) -> None:
    early, late = make_days(make_session, 1, 5)

    response = api_client.get(sessions_url(club), {"sort": "-starts_at"})

    assert [s["id"] for s in response.data["data"]] == [late.pk, early.pk]


# ---- Filters ----
def test_filter_by_activity_type(
    api_client: APIClient, club: Club, make_session: MakeSession
) -> None:
    make_session(activity_type=ActivityType.RUN_CLUB)
    tennis = make_session(activity_type=ActivityType.TENNIS_DOUBLES)

    response = api_client.get(sessions_url(club), {"activity_type": "tennis_doubles"})

    assert [s["id"] for s in response.data["data"]] == [tennis.pk]


def test_has_spots_excludes_full_sessions(
    api_client: APIClient,
    club: Club,
    other_member: User,
    make_session: MakeSession,
    notifier: Notifier,
) -> None:
    full = make_session(capacity=1)
    open_session = make_session(capacity=4)
    create_booking(
        session_id=full.pk, member=other_member, partner_id=None, now=NOW, notifier=notifier
    )

    response = api_client.get(sessions_url(club), {"has_spots": "true"})

    assert [s["id"] for s in response.data["data"]] == [open_session.pk]
    assert response.data["data"][0]["spots_left"] == 4


def test_unknown_query_parameter_is_400(api_client: APIClient, club: Club) -> None:
    response = api_client.get(sessions_url(club), {"stauts": "confirmed"})

    assert response.status_code == 400
    assert response.data["code"] == "invalid_query"
    assert response.data["errors"][0] == {
        "field": "stauts",
        "code": "unknown_parameter",
        "message": "Unknown query parameter.",
    }


def test_limit_above_maximum_is_400(api_client: APIClient, club: Club) -> None:
    response = api_client.get(sessions_url(club), {"limit": 101})

    assert response.status_code == 400
    assert response.data["errors"][0]["field"] == "limit"


# ---- Errors ----
def test_invalid_session_is_422_problem_details(api_client: APIClient, club: Club) -> None:
    response = api_client.post(
        sessions_url(club),
        session_payload(starts_at="2026-12-06T15:00:00Z", ends_at="2026-12-06T14:00:00Z"),
        format="json",
    )

    assert response.status_code == 422
    assert response["Content-Type"] == "application/problem+json"
    assert response.data["code"] == "validation_failed"
    assert response.data["errors"] == [
        {"field": "ends_at", "code": "before_start", "message": "Must be after starts_at."}
    ]


def test_missing_club_is_404_problem_details(api_client: APIClient, db: None) -> None:
    response = api_client.get("/v1/clubs/999/sessions")

    assert response.status_code == 404
    assert response.data["code"] == "not_found"


def test_unknown_url_is_404_problem_details(api_client: APIClient) -> None:
    response = api_client.get("/v1/does-not-exist")

    assert response.status_code == 404
    assert response["Content-Type"] == "application/problem+json"


def test_errors_carry_the_request_id(api_client: APIClient, db: None) -> None:
    response = api_client.get("/v1/clubs/999/sessions")

    assert response["X-Request-ID"].startswith("req_")
    assert response.data["request_id"] == response["X-Request-ID"]


# ----- Database -----
# Updated to include status checks for Logs & SQL Query Logging
def test_session_list_query_count_does_not_grow(
    api_client: APIClient, club: Club, make_session: MakeSession
) -> None:
    make_days(make_session, 1)
    with CaptureQueriesContext(connection) as one_session:
        assert api_client.get(sessions_url(club)).status_code == 200

    make_days(make_session, 2, 3, 4, 5, 6)
    with CaptureQueriesContext(connection) as six_sessions:
        assert api_client.get(sessions_url(club)).status_code == 200

    assert len(six_sessions.captured_queries) == len(one_session.captured_queries)


# ----- Security -----
def test_anonymous_request_creates_nothing(club: Club) -> None:
    APIClient().post(sessions_url(club), session_payload(), format="json")

    assert not Session.objects.filter(club=club).exists()


def test_anonymous_cannot_create_session(club: Club) -> None:
    response = APIClient().post(sessions_url(club), session_payload(), format="json")

    assert response.status_code == 401


# ---- Permissions and Tenant Isolation ----
def client_for(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_member_can_list_sessions(
    club: Club, other_member: User, make_session: MakeSession
) -> None:
    make_session()

    assert client_for(other_member).get(sessions_url(club)).status_code == 200


def test_member_cannot_create_session(club: Club, other_member: User) -> None:
    response = client_for(other_member).post(sessions_url(club), session_payload(), format="json")

    assert response.status_code == 403
    assert response.data["code"] == "forbidden"


def test_non_member_cannot_see_the_club(club: Club, django_user_model: Any) -> None:
    stranger = django_user_model.objects.create_user("jo")
    client = client_for(stranger)

    assert client.get(sessions_url(club)).status_code == 404
    assert client.post(sessions_url(club), session_payload(), format="json").status_code == 404


def test_non_member_cannot_see_a_session(
    club: Club, django_user_model: Any, make_session: MakeSession
) -> None:
    session = make_session()
    stranger = django_user_model.objects.create_user("jo")

    assert client_for(stranger).get(f"/v1/sessions/{session.pk}").status_code == 404


def test_owner_can_create_session(club: Club, django_user_model: Any) -> None:
    owner = django_user_model.objects.create_user("olivia")
    Membership.objects.create(club=club, user=owner, role=Role.OWNER)

    response = client_for(owner).post(sessions_url(club), session_payload(), format="json")

    assert response.status_code == 201


def test_member_of_one_club_cannot_see_another_clubs_session(
    club: Club, other_member: User, make_session: MakeSession
) -> None:
    session_in_a = make_session()  # in `club`, where sam is a member
    other_club = Club.objects.create(name="Kits Beach Pilates", time_zone="America/Vancouver")
    session_in_b = make_session(club=other_club)  # sam has no membership here
    client = client_for(other_member)

    assert client.get(f"/v1/sessions/{session_in_a.pk}").status_code == 200
    assert client.get(f"/v1/sessions/{session_in_b.pk}").status_code == 404


def test_member_cannot_change_or_delete_a_session(
    club: Club, other_member: User, make_session: MakeSession
) -> None:
    session = make_session()
    client = client_for(other_member)
    url = f"/v1/sessions/{session.pk}"

    patch = client.patch(url, {"title": "Hijacked"}, format="json")
    delete = client.delete(url)

    assert patch.status_code in (403, 405)
    assert delete.status_code in (403, 405)
    assert Session.objects.filter(pk=session.pk).exists()


# ---- API Security ----
# Mass assignment of club is ignored
def test_club_in_the_body_is_ignored(api_client: APIClient, club: Club) -> None:
    other_club = Club.objects.create(name="Kits Beach Pilates", time_zone="America/Vancouver")

    response = api_client.post(
        sessions_url(club), session_payload(club=other_club.pk), format="json"
    )

    assert response.status_code == 201
    assert response.data["club_id"] == club.pk
    assert not Session.objects.filter(club=other_club).exists()


def test_non_member_cannot_book_through_the_api(
    club: Club, django_user_model: Any, make_session: MakeSession
) -> None:
    """A non-member of a club cannot book a session in the club
    + Proving the endpoint actually uses that service."""
    session = make_session()
    stranger = django_user_model.objects.create_user("jo")

    response = client_for(stranger).post(f"/v1/sessions/{session.pk}/bookings", {}, format="json")

    assert response.status_code == 404


# ---- CSRF Protection ----
CSRF_TOKEN = "browserCsrfToken0123456789abcdef"  # 32 letters and digits, the format Django expects


def browser_client(user: User) -> APIClient:
    """A client that behaves like a logged-in browser: session cookie, CSRF enforced."""
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(user)
    return client


def test_browser_write_without_csrf_token_is_rejected(member: User, club: Club) -> None:
    before = Session.objects.filter(club=club).count()

    response = browser_client(member).post(sessions_url(club), session_payload(), format="json")

    assert response.status_code == 403
    assert Session.objects.filter(club=club).count() == before


def test_browser_write_with_csrf_token_is_accepted(member: User, club: Club) -> None:
    client = browser_client(member)
    client.cookies["csrftoken"] = CSRF_TOKEN

    response = client.post(
        sessions_url(club), session_payload(), format="json", HTTP_X_CSRFTOKEN=CSRF_TOKEN
    )

    assert response.status_code == 201


def test_bearer_token_write_needs_no_csrf_token(member: User, club: Club) -> None:
    client = APIClient(enforce_csrf_checks=True)
    access = RefreshToken.for_user(member).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    response = client.post(sessions_url(club), session_payload(), format="json")

    assert response.status_code == 201


# A GET needs no CSRF token
def test_browser_read_needs_no_csrf_token(member: User, club: Club) -> None:
    response = browser_client(member).get(sessions_url(club))

    assert response.status_code == 200


# A mismatched CSRF token is rejected
def test_browser_write_with_wrong_csrf_token_is_rejected(member: User, club: Club) -> None:
    client = browser_client(member)
    client.cookies["csrftoken"] = CSRF_TOKEN
    before = Session.objects.filter(club=club).count()

    response = client.post(
        sessions_url(club),
        session_payload(),
        format="json",
        HTTP_X_CSRFTOKEN="differentCsrfToken0123456789abcd",
    )

    assert response.status_code == 403
    assert Session.objects.filter(club=club).count() == before


# ---- Logs & SQL Query Logging ----
