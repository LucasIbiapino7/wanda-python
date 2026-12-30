"""Sonda HTTP em outro processo, com OpenAI local e exportação em memória."""

from contextlib import contextmanager, redirect_stderr
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
from threading import Thread
import time
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from opentelemetry import _logs, trace
from opentelemetry.sdk._logs.export import InMemoryLogExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from conferir_logs import conferir_falha, interpretar, pedido_validacao, requisicao

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


class OpenAILocal(BaseHTTPRequestHandler):
    marcador = f"wanda_conferencia_openai_{uuid4().hex}"

    def do_POST(self):
        corpo = json.dumps({"error": {"message": self.marcador, "type": "invalid_request_error"}}).encode()
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, formato, *args):
        pass


@contextmanager
def openai_local():
    with ThreadingHTTPServer(("127.0.0.1", 0), OpenAILocal) as servidor:
        thread = Thread(target=servidor.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{servidor.server_port}/v1"
        finally:
            servidor.shutdown()
            thread.join(timeout=5)


@contextmanager
def wanda_http(app):
    with socket.socket() as porta:
        porta.bind(("127.0.0.1", 0))
        servidor = uvicorn.Server(uvicorn.Config(app, log_config=None))
        thread = Thread(target=servidor.run, kwargs={"sockets": [porta]}, daemon=True)
        thread.start()
        try:
            limite = time.monotonic() + 5
            while not servidor.started:
                if not thread.is_alive() or time.monotonic() >= limite:
                    raise RuntimeError("a sonda HTTP não iniciou")
                time.sleep(0.02)
            yield f"http://127.0.0.1:{porta.getsockname()[1]}/api"
        finally:
            servidor.should_exit = True
            thread.join(timeout=5)


def conferir_evento(spans, trace_id, marcador, tipo, descricao, somente_tipo=False):
    spans = [span for span in spans if format(span.context.trace_id, "032x") == trace_id]
    eventos = [evento for span in spans for evento in span.events if evento.name == "exception"]
    problemas = []
    if not any(str(evento.attributes.get("exception.type", "")).split(".")[-1] == tipo for evento in eventos):
        problemas.append(f"{descricao}: evento com tipo da exceção ausente")
    if any(marcador in str(evento.attributes) for evento in eventos):
        problemas.append(f"{descricao}: marcador da mensagem presente no evento do trace")
    if any(marcador in (span.status.description or "") for span in spans):
        problemas.append(f"{descricao}: marcador da mensagem presente no status do trace")
    if any(marcador in str(span.attributes) for span in spans):
        problemas.append(f"{descricao}: marcador da mensagem presente nos atributos do span")
    if somente_tipo and any(set(evento.attributes) - {"exception.type"} for evento in eventos):
        problemas.append(f"{descricao}: evento contém campos além do tipo da exceção")
    return problemas


def main():
    exportador = InMemorySpanExporter()
    exportador_logs = InMemoryLogExporter()
    saida = StringIO()
    marcador = f"wanda_conferencia_funcao_{uuid4().hex}"
    codigo = "def strategy(bit8, bit16, bit32, firewall, opp_last):\n    return 'BIT8'\n"
    trace_inesperado, trace_openai = uuid4().hex, uuid4().hex
    with openai_local() as base_url, redirect_stderr(saida), patch.dict(os.environ, {
        "OTEL_ENABLED": "true", "OPENAI_API_KEY": "chave-sintetica", "OPENAI_BASE_URL": base_url,
        "LOG_FORMAT": "json", "LOG_LEVEL": "INFO",
    }), patch(
        "opentelemetry.exporter.otlp.proto.grpc.trace_exporter.OTLPSpanExporter", return_value=exportador,
    ), patch(
        "opentelemetry.exporter.otlp.proto.grpc._log_exporter.OTLPLogExporter",
        return_value=exportador_logs,
    ):
        from wanda_python.app import app

        with wanda_http(app) as url:
            pedir = partial(requisicao, url, "POST", "/feedback")
            pedir(500, pedido_validacao(codigo, marcador), trace_id=trace_inesperado)
            desde_openai = len(saida.getvalue())
            pedir(200, pedido_validacao(codigo), trace_id=trace_openai)
            logs_openai = saida.getvalue()[desde_openai:]
        trace.get_tracer_provider().force_flush()
        _logs.get_logger_provider().force_flush()

    spans = exportador.get_finished_spans()
    problemas = conferir_evento(spans, trace_inesperado, marcador, "ValueError", "erro inesperado")
    problemas += conferir_evento(
        spans, trace_openai, OpenAILocal.marcador, "BadRequestError", "OpenAI", somente_tipo=True,
    )
    linhas = [interpretar(linha) for linha in logs_openai.splitlines()]
    problemas += conferir_falha(linhas, "ERROR", {"error_type": "BadRequestError"})
    if OpenAILocal.marcador in logs_openai:
        problemas.append("OpenAI: marcador da mensagem presente no log")
    exportados = [registro.log_record for registro in exportador_logs.get_finished_logs()]
    if not exportados:
        problemas.append("exportador de logs em memória não recebeu registros")
    if any(
        segredo in str(registro.body) or segredo in str(registro.attributes)
        for registro in exportados for segredo in (marcador, OpenAILocal.marcador)
    ):
        problemas.append("marcador da mensagem presente nos logs exportados")
    print(json.dumps(problemas))


if __name__ == "__main__":
    main()
