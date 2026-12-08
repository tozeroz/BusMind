from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.api_response import error_response
from app.core.intelligence_exceptions import BusinessError

# HTTP status -> business code used by the unified response envelope.  The
# last two digits are reserved for more specific codes assigned at raise time.
_HTTP_STATUS_CODES = {
    400: 40000,
    401: 40100,
    403: 40300,
    404: 40400,
    405: 40500,
    409: 40900,
    422: 42200,
    429: 42900,
    500: 50000,
    503: 50300,
}

_HTTP_STATUS_MESSAGES = {
    400: "请求参数不合法",
    401: "请先登录后再访问",
    403: "没有访问该资源的权限",
    404: "请求的资源不存在",
    405: "请求方法不被支持",
    409: "资源状态冲突",
    422: "请求参数校验失败",
    429: "请求过于频繁，请稍后重试",
    500: "服务器内部错误",
    503: "服务暂不可用，请稍后重试",
}


def _looks_like_envelope(detail: object) -> bool:
    """Return True when ``HTTPException.detail`` is already an API envelope."""

    return (
        isinstance(detail, dict)
        and "code" in detail
        and "message" in detail
        and "trace_id" in detail
    )


async def http_exception_handler(
    _: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Normalize ``HTTPException`` into ``{code,message,data,trace_id}``.

    Most auth failures raise a plain string ``detail``.  A few legacy user
    endpoints already pass a full envelope as ``detail``; keeping that shape
    preserves the existing frontend contract while the rest of the API moves to
    the unified envelope.
    """

    detail = exc.detail
    headers = getattr(exc, "headers", None)

    if _looks_like_envelope(detail):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail},
            headers=headers,
        )

    message = str(detail).strip() if detail else ""
    if not message:
        message = _HTTP_STATUS_MESSAGES.get(exc.status_code, "请求失败")
    body = error_response(
        _HTTP_STATUS_CODES.get(exc.status_code, exc.status_code * 100),
        message,
    ).model_dump(mode="json")
    return JSONResponse(status_code=exc.status_code, content=body, headers=headers)


async def business_error_handler(_: Request, exc: BusinessError) -> JSONResponse:
    body = error_response(exc.code, exc.message).model_dump(mode="json")
    return JSONResponse(status_code=exc.http_status, content=body)


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    location = ".".join(str(item) for item in first.get("loc", []) if item != "body")
    detail = first.get("msg", "请求参数不合规")
    message = f"参数校验失败: {location} {detail}".strip()
    body = error_response(42200, message).model_dump(mode="json")
    return JSONResponse(status_code=422, content=body)


def register_intelligence_exception_handlers(app: FastAPI) -> None:
    """Register handlers needed by engineer-B routers.

    Team A can call this once in the shared FastAPI application. Existing global
    handlers can be retained instead if they already produce the same envelope.
    """

    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(BusinessError, business_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
