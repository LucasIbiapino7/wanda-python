import logging
import os
import warnings
from collections.abc import Mapping
from copy import copy
from traceback import walk_tb
from pythonjsonlogger import jsonlogger
from opentelemetry import trace


def safe_stack_trace(error: BaseException) -> str:
    lines = []
    seen = set()

    def visit(current: BaseException) -> None:
        if id(current) in seen:
            return
        seen.add(id(current))
        chained = current.__cause__
        if chained is None and not current.__suppress_context__:
            chained = current.__context__
        if chained is not None:
            visit(chained)
        lines.append(type(current).__name__)
        for frame, lineno in walk_tb(current.__traceback__):
            code = frame.f_code
            lines.append('File "%s", line %s, in %s' % (code.co_filename, lineno, code.co_name))
        if isinstance(current, BaseExceptionGroup):
            for nested in current.exceptions:
                visit(nested)

    visit(error)
    return '\n'.join(lines)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        stack = getattr(record, 'stack_trace', '')
        if stack:
            message += ' stack_trace=%s' % stack.replace('\n', ' | ')
        return message


class LogContextFilter(logging.Filter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def filter(self, record: logging.LogRecord) -> logging.LogRecord:
        record = copy(record)
        # O Uvicorn fornece uma segunda mensagem só para a saída colorida.
        record.__dict__.pop('color_message', None)
        error = record.exc_info[1] if record.exc_info else None
        if error is None and isinstance(record.msg, BaseException):
            error = record.msg
        if error is None:
            args = record.args.values() if isinstance(record.args, Mapping) else record.args
            error = next((arg for arg in (args or ()) if isinstance(arg, BaseException)), None)
        if error is not None:
            # Bibliotecas podem interpolar a própria exceção na mensagem do log.
            record.msg = 'Falha. error_type=%s'
            record.args = (type(error).__name__,)
            if record.levelno >= logging.ERROR:
                record.stack_trace = safe_stack_trace(error)
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        ctx = trace.get_current_span().get_span_context()
        record.service = self.service
        record.trace_id = format(ctx.trace_id, '032x') if ctx.is_valid else ''
        record.span_id = format(ctx.span_id, '016x') if ctx.is_valid else ''
        if record.levelname == 'WARNING':
            record.levelname = 'WARN'
        return record


def _proteger_codigo_do_aluno() -> None:
    """Impede que bibliotecas e o próprio Python levem código do aluno aos logs."""
    # Em DEBUG, estas bibliotecas registram o prompt, que contém o código do aluno.
    nivel = max(logging.getLogger().level, logging.INFO)
    for nome in ('openai', 'httpx', 'httpcore'):
        logging.getLogger(nome).setLevel(nivel)

    # compile() e ast.parse() emitem SyntaxWarning com trechos do código analisado.
    # O filtro vale para o processo todo porque catch_warnings() não é seguro entre threads.
    warnings.filterwarnings('ignore', category=SyntaxWarning)


def setup_logging(otel_handler: logging.Handler | None = None) -> None:
    handler = logging.StreamHandler()
    safe_context = LogContextFilter(os.getenv('SERVICE_NAME') or 'wanda-python')
    handler.addFilter(safe_context)
    if os.getenv('LOG_FORMAT') == 'json':
        fmt = jsonlogger.JsonFormatter(
            '%(asctime)s %(levelname)s %(name)s %(message)s %(service)s %(trace_id)s %(span_id)s',
            rename_fields={'asctime': 'timestamp', 'levelname': 'level', 'name': 'logger'},
        )
    else:
        fmt = TextFormatter(
            '%(asctime)s [%(trace_id)s,%(span_id)s] %(levelname)-5s %(name)s - %(message)s',
        )
    handler.setFormatter(fmt)

    root = logging.getLogger()
    log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
    root.setLevel(getattr(logging, log_level, logging.INFO))
    root.handlers.clear()
    root.addHandler(handler)
    if otel_handler is not None:
        otel_handler.addFilter(safe_context)
        root.addHandler(otel_handler)

    for name in ('uvicorn', 'uvicorn.error', 'uvicorn.asgi', 'uvicorn.access'):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.setLevel(logging.NOTSET)
        logger.propagate = True
    logging.getLogger('uvicorn.access').disabled = True

    _proteger_codigo_do_aluno()

