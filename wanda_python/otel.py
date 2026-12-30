import os
from collections.abc import Iterator
from contextlib import contextmanager
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.propagate import set_global_textmap
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
# Logs
from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter


@contextmanager
def openai_chat_span(tracer: trace.Tracer) -> Iterator[trace.Span]:
    with tracer.start_as_current_span(
        'openai.chat', record_exception=False, set_status_on_exception=False,
    ) as span:
        try:
            yield span
        except Exception as error:
            span.add_event('exception', {'exception.type': type(error).__name__})
            span.set_status(trace.StatusCode.ERROR)
            raise


def configure_otel() -> LoggingHandler | None:
    # Telemetria (OTLP/gRPC) só liga se explicitamente habilitada.
    # Desligada por padrão: evita o panico de fork()/gRPC quando nao ha collector
    # no ar, que corrompe os containers de partida. Em producao, com o collector
    # disponivel, defina OTEL_ENABLED=true para reativar.
    enabled = os.getenv("OTEL_ENABLED", "false").lower() == "true"
    set_global_textmap(TraceContextTextMapPropagator())

    resource = Resource.create({
        "service.name": os.getenv("OTEL_SERVICE_NAME") or "wanda-python"
    })

    provider = TracerProvider(resource=resource, sampler=ALWAYS_ON)
    trace.set_tracer_provider(provider)
    if not enabled:
        return None

    endpoint = os.getenv("OTEL_ENDPOINT") or "http://localhost:4317"
    exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    return _configure_logs(resource, endpoint)


def _configure_logs(resource: Resource, endpoint: str) -> LoggingHandler:
    logger_provider = LoggerProvider(resource=resource)
    exporter = OTLPLogExporter(endpoint=endpoint, insecure=True)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(exporter))
    set_logger_provider(logger_provider)
    return LoggingHandler(logger_provider=logger_provider)
