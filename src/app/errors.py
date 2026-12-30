"""Errors, returned to the caller in one consistent shape."""

from collections.abc import Mapping


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, headers: Mapping[str, str] | None = None
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = dict(headers or {})


def upstream_changed(detail: str) -> ApiError:
    """The source page is not recognized. This must never be reported as an empty result."""
    return ApiError(
        502, "UPSTREAM_CHANGED", f"The source site's page layout is not recognized: {detail}."
    )
