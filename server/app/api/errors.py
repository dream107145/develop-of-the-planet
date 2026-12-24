"""One error shape for the whole API: {"error": {code, message, request_id, fields?}} (doc 06)."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.domain.errors import RuleError

log = logging.getLogger("app.api")

STATUS = {"NOT_FOUND": 404, "TOO_LARGE": 413, "RATE_LIMITED": 429}
STATUS |= dict.fromkeys(("AUTHENTICATION_REQUIRED", "SECOND_STEP_REQUIRED"), 401)
STATUS |= dict.fromkeys(("FORBIDDEN", "EMAIL_UNCONFIRMED", "SUSPENDED"), 403)
STATUS |= dict.fromkeys(("CHARTER_UNAVAILABLE", "DUPLICATE_CHARTER", "CONFLICT", "STALE_PREVIEW"), 409)
HTTP_CODES = {401: "AUTHENTICATION_REQUIRED", 403: "FORBIDDEN", 404: "NOT_FOUND", 429: "RATE_LIMITED"}


def problem(request: Request, status: int, code: str, message: str, **extra) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "")
    body = {"code": code, "message": message, "request_id": request_id, **extra}
    return JSONResponse({"error": body}, status, headers={"X-Request-ID": request_id})


def install(app: FastAPI) -> None:
    @app.exception_handler(RuleError)
    async def rule_error(request: Request, exc: RuleError):
        return problem(request, STATUS.get(exc.code, 422), exc.code, exc.detail or exc.code)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        # Name the fields only. The rejected values may hold a password.
        fields = [{"field": ".".join(map(str, e["loc"])), "problem": e["msg"]} for e in exc.errors()]
        return problem(request, 422, "INVALID_REQUEST", "The request is not valid.", fields=fields)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = HTTP_CODES.get(exc.status_code, "INVALID_REQUEST")
        return problem(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.error("request %s failed", getattr(request.state, "request_id", ""), exc_info=exc)
        return problem(request, 500, "INTERNAL", "Something went wrong on the server.")
