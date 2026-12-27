"""Hata sözleşmesi: tüm hatalar ``{error, message, field, request_id}`` döner."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from seqlab.api.schemas import ErrorResponse
from seqlab.core.sequence import SequenceError, SequenceTooLongError
from seqlab.services.alignment_service import InvalidParameterError, UnknownMatrixError
from seqlab.services.limits import CellLimitError, ResourceBusyError

_HTTP_ERRORS = {
    404: ("not_found", "Kaynak bulunamadı."),
    405: ("method_not_allowed", "Bu yol için yöntem desteklenmiyor."),
}


def error_response(
    request: Request, status: int, error: str, message: str, field: str | None = None
) -> JSONResponse:
    """Sözleşmeye uygun hata yanıtı üretir."""
    body = ErrorResponse(
        error=error, message=message, field=field, request_id=request.state.request_id
    )
    return JSONResponse(body.model_dump(), status_code=status)


def _sequence_error(request: Request, exc: SequenceError) -> JSONResponse:
    field = getattr(exc, "field", None)
    return error_response(request, 400, "validation_error", str(exc), field)


def _too_long(request: Request, exc: SequenceTooLongError) -> JSONResponse:
    field = getattr(exc, "field", None)
    return error_response(request, 413, "sequence_too_long", str(exc), field)


def _invalid_parameter(request: Request, exc: InvalidParameterError) -> JSONResponse:
    return error_response(request, 400, "validation_error", str(exc), exc.field)


def _unknown_matrix(request: Request, exc: UnknownMatrixError) -> JSONResponse:
    return error_response(request, 400, "unknown_matrix", exc.args[0], exc.field)


def _busy(request: Request, exc: ResourceBusyError) -> JSONResponse:
    response = error_response(request, 429, exc.code, str(exc))
    response.headers["Retry-After"] = str(exc.retry_after_seconds)
    return response


def _too_many_cells(request: Request, exc: CellLimitError) -> JSONResponse:
    return error_response(request, 413, "too_many_cells", str(exc), exc.field)


def _schema_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    location = [str(part) for part in exc.errors()[0]["loc"]]
    if len(location) > 1:
        location = location[1:]  # "body", "query" gibi kaynak adını at
    field = ".".join(location)
    return error_response(request, 422, "schema_error", f"Geçersiz istek alanı: {field}", field)


def _http_error(request: Request, exc: HTTPException) -> JSONResponse:
    error, message = _HTTP_ERRORS.get(exc.status_code, ("http_error", str(exc.detail)))
    return error_response(request, exc.status_code, error, message)


def register_error_handlers(app: FastAPI) -> None:
    """Hata işleyicilerini uygulamaya bağlar.

    Beklenmeyen istisnalar istek ara katmanında yakalanır (bkz. ``app.py``).
    Yalnızca bilinmeyen matris 400'e eşlenir; diğer ``KeyError``'lar programlama
    hatasıdır ve 500 döner.
    """
    app.add_exception_handler(SequenceError, _sequence_error)
    app.add_exception_handler(SequenceTooLongError, _too_long)
    app.add_exception_handler(InvalidParameterError, _invalid_parameter)
    app.add_exception_handler(UnknownMatrixError, _unknown_matrix)
    app.add_exception_handler(RequestValidationError, _schema_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(ResourceBusyError, _busy)
    app.add_exception_handler(CellLimitError, _too_many_cells)
