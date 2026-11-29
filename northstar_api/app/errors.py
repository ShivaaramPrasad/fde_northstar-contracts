"""Every error response has the shape {"detail": {"code": ..., "message": ..., ...extra}}."""
import logging

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger('northstar')


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra


def not_found(what: str) -> ApiError:
    """Used both for 'does not exist' and 'outside your scope', so restricted data stays hidden."""
    return ApiError(404, f'{what.upper()}_NOT_FOUND', f'{what.capitalize()} not found.')


def forbidden(code: str, message: str) -> ApiError:
    return ApiError(403, code, message)


def validation_error(errors: dict[str, str]) -> ApiError:
    return ApiError(422, 'VALIDATION_ERROR', 'Request has invalid fields.', errors=errors)


def _body(code: str, message: str, **extra) -> dict:
    return {'detail': {'code': code, 'message': message, **extra}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError):
        return JSONResponse(_body(exc.code, exc.message, **exc.extra), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def request_validation(_: Request, exc: RequestValidationError):
        errors = {}
        for err in exc.errors():
            loc = [str(p) for p in err['loc'] if p not in ('body', 'query', 'path')]
            errors['.'.join(loc) or 'body'] = err['msg']
        return JSONResponse(_body('VALIDATION_ERROR', 'Request has invalid fields.', errors=errors), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        code = {404: 'NOT_FOUND', 405: 'METHOD_NOT_ALLOWED'}.get(exc.status_code, 'HTTP_ERROR')
        return JSONResponse(_body(code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(psycopg.OperationalError)
    async def db_down(_: Request, exc: psycopg.OperationalError):
        log.exception('database unavailable')
        return JSONResponse(_body('DATABASE_UNAVAILABLE', 'Database is unavailable. Nothing was saved.'), status_code=503)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception):
        log.exception('unhandled error')
        return JSONResponse(_body('INTERNAL_ERROR', 'Unexpected server error. Nothing was saved.'), status_code=500)
