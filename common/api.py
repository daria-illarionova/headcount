from typing import Any

from rest_framework.response import Response
from rest_framework.views import exception_handler

from common.exceptions import Conflict, DomainError, Gone, Invalid, NotFound

STATUS_FOR_ERROR: dict[type[DomainError], int] = {
    NotFound: 404,
    Conflict: 409,
    Gone: 410,
    Invalid: 422,
}


def problem_details_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Turn domain errors into Problem Details. Everything else: DRF's default (for now)."""
    if not isinstance(exc, DomainError):
        return exception_handler(exc, context)

    status = next(
        (s for cls, s in STATUS_FOR_ERROR.items() if isinstance(exc, cls)), 400
    )
    body = {
        "type": f"https://headcount.example/problems/{exc.code.replace('_', '-')}",
        "title": exc.code.replace("_", " ").capitalize(),
        "status": status,
        "detail": exc.detail,
        "instance": context["request"].path,
        "code": exc.code,
    }
    return Response(body, status=status, content_type="application/problem+json")
