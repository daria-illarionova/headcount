from typing import Any

from rest_framework import serializers
from rest_framework.request import Request

from common.api import validation_errors
from common.exceptions import BadRequest


def validated_query(
    serializer_class: type[serializers.Serializer[Any]], request: Request
) -> dict[str, Any]:
    """Validate query parameters. Unknown or invalid ones are a 400, not silently ignored."""
    allowed = set(serializer_class().fields)
    errors = [
        {"field": name, "code": "unknown_parameter", "message": "Unknown query parameter."}
        for name in sorted(set(request.query_params) - allowed)
    ]
    serializer = serializer_class(data=request.query_params)
    if not serializer.is_valid():
        errors += validation_errors(serializer.errors)
    if errors:
        raise BadRequest("invalid_query", "Invalid query parameters.", errors)
    return dict(serializer.validated_data)
