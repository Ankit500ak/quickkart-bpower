"""Standard error shape for the whole API:

    {"detail": {"code": "<machine_code>", "message": "<human message>"}}

Every failure — our own ApiError, FastAPI's HTTPException, and request
validation errors — is normalised to this shape by the handlers in main.py.
"""

from fastapi import status


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def error_body(code: str, message: str) -> dict:
    return {"detail": {"code": code, "message": message}}


# Convenience constructors for the common cases.
def bad_request(message: str, code: str = "bad_request") -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, code, message)


def unauthorized(message: str = "Not authenticated", code: str = "unauthorized") -> ApiError:
    return ApiError(status.HTTP_401_UNAUTHORIZED, code, message)


def forbidden(message: str = "You do not have permission to do this", code: str = "forbidden") -> ApiError:
    return ApiError(status.HTTP_403_FORBIDDEN, code, message)


def not_found(message: str = "Resource not found", code: str = "not_found") -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, code, message)


def conflict(message: str, code: str = "conflict") -> ApiError:
    return ApiError(status.HTTP_409_CONFLICT, code, message)


def too_many_requests(
    message: str = "Too many attempts — please try again later",
    code: str = "rate_limited",
) -> ApiError:
    return ApiError(status.HTTP_429_TOO_MANY_REQUESTS, code, message)
