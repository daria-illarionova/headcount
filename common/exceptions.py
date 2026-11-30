class DomainError(Exception):
    """A business rule refused the request. `code` matches the API error catalog."""

    code = "domain_error"

    def __init__(self, code: str | None = None, detail: str = "") -> None:
        self.code = code or self.code
        self.detail = detail
        super().__init__(detail or self.code)


class NotFound(DomainError):
    code = "not_found"


class Conflict(DomainError):
    code = "conflict"


class Gone(DomainError):
    code = "gone"


class Invalid(DomainError):
    code = "validation_failed"
