import logging
from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404, HttpRequest, JsonResponse
from rest_framework import exceptions as drf
from rest_framework.response import Response
from rest_framework.views import exception_handler

from common.exceptions import BadRequest, Conflict, DomainError, Gone, Invalid, NotFound
from common.request_id import get_request_id

logger = logging.getLogger(__name__)

PROBLEM_JSON = "application/problem+json"

STATUS_FOR_ERROR: dict[type[DomainError], int] = {
    BadRequest: 400,
    NotFound: 404,
    Conflict: 409,
    Gone: 410,
    Invalid: 422,
}

# DRF's built-in error codes → Headcount's error catalog
DRF_CODE_ALIASES = {
    "not_authenticated": "unauthenticated",
    "authentication_failed": "unauthenticated",
    "permission_denied": "forbidden",
    "parse_error": "bad_request",
}

# Headers DRF sets on errors that must survive the rewrite
PRESERVED_HEADERS = ("WWW-Authenticate", "Retry-After", "Allow")


def problem(
    status: int,
    code: str,
    detail: str = "",
    instance: str = "",
    errors: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": f"https://headcount.example/problems/{code.replace('_', '-')}",
        "title": code.replace("_", " ").capitalize(),
        "status": status,
        "detail": detail,
        "instance": instance,
        "code": code,
        "request_id": get_request_id(),
    }
    if errors:
        body["errors"] = errors
    return body


def validation_errors(detail: Any) -> list[dict[str, str]]:
    """Flatten DRF's {"field": [message, ...]} into the spec's errors list."""
    items = detail.items() if isinstance(detail, dict) else [("non_field_errors", detail)]
    errors = []
    for field, messages in items:
        for message in messages if isinstance(messages, list) else [messages]:
            errors.append(
                {
                    "field": field,
                    "code": getattr(message, "code", "invalid"),
                    "message": str(message),
                }
            )
    return errors


def problem_response(body: dict[str, Any], headers: dict[str, str] | None = None) -> Response:
    return Response(body, status=body["status"], headers=headers, content_type=PROBLEM_JSON)


def problem_details_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """Every error raised inside a DRF view becomes Problem Details."""
    path = context["request"].path

    if isinstance(exc, DomainError):
        status = next((s for cls, s in STATUS_FOR_ERROR.items() if isinstance(exc, cls)), 400)
        return problem_response(problem(status, exc.code, exc.detail, path, exc.errors))

    if isinstance(exc, drf.ValidationError):
        errors = validation_errors(exc.detail)
        return problem_response(
            problem(422, "validation_failed", "Request validation failed.", path, errors)
        )

    if isinstance(exc, Http404):
        exc = drf.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = drf.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled error on %s", path, exc_info=exc)
        return problem_response(
            problem(
                500,
                "internal_error",
                "Something went wrong. Quote the request_id if you report it.",
                path,
            )
        )

    code = getattr(exc, "default_code", "error")
    code = DRF_CODE_ALIASES.get(code, code)
    headers = {name: response[name] for name in PRESERVED_HEADERS if name in response}
    return problem_response(
        problem(response.status_code, code, str(getattr(exc, "detail", "")), path), headers
    )


def not_found_view(request: HttpRequest, exception: Exception) -> JsonResponse:
    """Unknown URLs (outside DRF views) also get Problem Details."""
    return JsonResponse(
        problem(404, "not_found", "No such endpoint.", request.path),
        status=404,
        content_type=PROBLEM_JSON,
    )
