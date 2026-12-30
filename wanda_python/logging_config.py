import logging
import os
import warnings
from copy import copy
from pythonjsonlogger import jsonlogger
from opentelemetry import trace


class LogContextFilter(logging.Filter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def filter(self, record: logging.LogRecord) -> logging.LogRecord:
        record = copy(record)
        # O Uvicorn fornece uma segunda mensagem só para a saída colorida.
        record.__dict__.pop('color_message', None)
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
    handler.addFilter(LogContextFilter(os.getenv('SERVICE_NAME') or 'wanda-python'))
    if os.getenv('LOG_FORMAT') == 'json':
        fmt = jsonlogger.JsonFormatter(
            '%(asctime)s %(levelname)s %(name)s %(message)s %(service)s %(trace_id)s %(span_id)s',
            rename_fields={'asctime': 'timestamp', 'levelname': 'level', 'name': 'logger'},
        )
    else:
        fmt = logging.Formatter(
            '%(asctime)s [%(trace_id)s,%(span_id)s] %(levelname)-5s %(name)s - %(message)s',
        )
    handler.setFormatter(fmt)

    root = logging.getLogger()
    log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
    root.setLevel(getattr(logging, log_level, logging.INFO))
    root.handlers.clear()
    root.addHandler(handler)
    if otel_handler is not None:
        root.addHandler(otel_handler)

    for name in ('uvicorn', 'uvicorn.error', 'uvicorn.asgi', 'uvicorn.access'):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.setLevel(logging.NOTSET)
        logger.propagate = True
    logging.getLogger('uvicorn.access').disabled = True

    _proteger_codigo_do_aluno()

