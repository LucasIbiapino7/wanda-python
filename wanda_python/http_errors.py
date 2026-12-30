import logging
from contextlib import AbstractContextManager, nullcontext

from fastapi import Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from opentelemetry import trace
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from wanda_python.logging_config import safe_stack_trace

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


def _route(scope: Scope) -> str:
    return getattr(scope.get('route'), 'path', '-')


async def log_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    logger.info('Pedido malformado. route=%s status=%s error_type=%s',
                _route(request.scope), 422, type(error).__name__)
    return await request_validation_exception_handler(request, error)


class LoggedResponseError(Exception):
    """Pede ao servidor que encerre uma resposta já iniciada após uma falha registrada."""


def is_new_server_error(record: logging.LogRecord) -> bool:
    error = record.exc_info[1] if record.exc_info else None
    return not isinstance(error, LoggedResponseError)


class PropagateResponseErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.app(scope, receive, send)
        if scope.get('wanda_response_failed'):
            raise LoggedResponseError


class LogUnexpectedErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        status = None

        async def track_status(message: Message) -> None:
            nonlocal status
            if message['type'] == 'http.response.start':
                status = message['status']
            await send(message)

        try:
            await self.app(scope, receive, track_status)
        except Exception as error:
            error_type = type(error).__name__
            stack = safe_stack_trace(error)
            span = trace.get_current_span()
            error_span: AbstractContextManager[trace.Span] = nullcontext(span)
            # A instrumentação encerra o span HTTP ao enviar o último fragmento do corpo.
            if not span.is_recording() and span.get_span_context().is_valid:
                error_span = tracer.start_as_current_span('http.response.error')
            with error_span as span:
                logger.error('Erro inesperado. route=%s status=%s error_type=%s',
                             _route(scope), status if status is not None else 500, error_type,
                             extra={'stack_trace': stack})
                span.add_event('exception', {'exception.type': error_type, 'exception.stacktrace': stack})
                span.set_status(trace.StatusCode.ERROR)
            if status is None:
                await PlainTextResponse('Internal Server Error', status_code=500)(scope, receive, send)
            else:
                # Propaga fora da instrumentação para ela não capturar a exceção original.
                scope['wanda_response_failed'] = True
