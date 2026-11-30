from typing import Any
from urllib.parse import parse_qs, urlparse

from rest_framework.exceptions import NotFound as DRFNotFound
from rest_framework.pagination import Cursor, CursorPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import BadRequest


class HeadcountCursorPagination(CursorPagination):
    """The spec's list format: {data, has_more, next_cursor}. ADR 0003."""

    page_size = 20
    page_size_query_param = "limit"
    max_page_size = 100
    cursor_query_param = "cursor"
    ordering = ("starts_at", "id")

    def get_ordering(self, request: Request, queryset: Any, view: APIView) -> tuple[str, ...]:
        if request.query_params.get("sort") == "-starts_at":
            return ("-starts_at", "-id")
        return ("starts_at", "id")

    def decode_cursor(self, request: Request) -> Cursor | None:
        try:
            return super().decode_cursor(request)
        except DRFNotFound as exc:
            raise BadRequest("invalid_cursor", "The cursor is invalid.") from exc

    def get_paginated_response(self, data: Any) -> Response:
        return Response(
            {"data": data, "has_more": self.has_next, "next_cursor": self._next_cursor()}
        )

    def _next_cursor(self) -> str | None:
        link = self.get_next_link()
        if link is None:
            return None
        return parse_qs(urlparse(link).query)[self.cursor_query_param][0]
