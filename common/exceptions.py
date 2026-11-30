class DomainError(Exception):
    """A rule refused the request. `code` matches the API error catalog."""

    code = "domain_error"

    def __init__(
        self,
        code: str | None = None,
        detail: str = "",
        errors: list[dict[str, str]] | None = None,
    ) -> None:
        self.code = code or self.code
        self.detail = detail
        self.errors = errors or []
        super().__init__(detail or self.code)


class BadRequest(DomainError):
    code = "bad_request"


class NotFound(DomainError):
    code = "not_found"


class Conflict(DomainError):
    code = "conflict"


class Gone(DomainError):
    code = "gone"


class Invalid(DomainError):
    code = "validation_failed"
