"""Sonda HTTP em outro processo, com OpenAI local e exportação em memória."""

from contextlib import contextmanager, redirect_stderr
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import logging
import os
from pathlib import Path
import socket
import sys
from threading import Thread
import time
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from fastapi import Request
from opentelemetry import _logs, trace
from opentelemetry.sdk._logs.export import InMemoryLogExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from starlette.background import BackgroundTask
from starlette.responses import JSONResponse

from conferir_logs import conferir_falha, interpretar, pedido_validacao, requisicao

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

MARCADOR_PILHA = "wanda_conferencia_texto_da_linha"


def erro_encadeado(marcador):
    try:
        raise SyntaxError(marcador, ("<sintetico>", 1, 1, MARCADOR_PILHA))  # wanda_conferencia_texto_da_linha
    except SyntaxError as erro:
        raise ValueError(marcador) from erro


class OpenAILocal(BaseHTTPRequestHandler):
    marcador = f"wanda_conferencia_openai_{uuid4().hex}"
    resposta_incompleta = False

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        if self.resposta_incompleta:
            corpo = json.dumps({"choices": []}).encode()
            self.send_response(200)
        else:
            corpo = json.dumps({"error": {"message": self.marcador, "type": "invalid_request_error"}}).encode()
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
    if any(segredo in str(evento.attributes) for evento in eventos for segredo in (marcador, MARCADOR_PILHA)):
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
    trace_inesperado, trace_tardio, trace_biblioteca, trace_openai = (uuid4().hex for _ in range(4))
    trace_openai_incompleto = uuid4().hex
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

        @app.post("/api/conferencia/{id}")
        async def falha_inesperada(request: Request):
            erro_encadeado((await request.json())["marcador"])

        @app.post("/api/conferencia-tardia")
        async def falha_tardia(request: Request):
            segredo = (await request.json())["marcador"]
            return JSONResponse({}, background=BackgroundTask(erro_encadeado, segredo))

        @app.post("/api/conferencia-biblioteca")
        async def falha_biblioteca(request: Request):
            try:
                erro_encadeado((await request.json())["marcador"])
            except ValueError as erro:
                biblioteca = logging.getLogger("biblioteca.sintetica")
                biblioteca.exception("Falha: %s", erro)
                biblioteca.warning("Falha contornada: %s", erro, exc_info=True)
                biblioteca.warning("Falha contornada: %(erro)s", {"erro": erro})
                biblioteca.info(erro)
            return {}

        with wanda_http(app) as url:
            pedir = partial(requisicao, url, "POST", "/feedback")
            corpo_500 = requisicao(url, "POST", "/conferencia/123", 500, {"marcador": marcador}, trace_inesperado)
            corpo_tardio = requisicao(url, "POST", "/conferencia-tardia", 200, {"marcador": marcador}, trace_tardio)
            requisicao(url, "POST", "/conferencia-biblioteca", 200, {"marcador": marcador}, trace_biblioteca)
            desde_openai = len(saida.getvalue())
            pedir(200, pedido_validacao(codigo), trace_id=trace_openai)
            logs_openai = saida.getvalue()[desde_openai:]
            OpenAILocal.resposta_incompleta = True
            pedir(500, pedido_validacao(codigo), trace_id=trace_openai_incompleto)
        trace.get_tracer_provider().force_flush()
        _logs.get_logger_provider().force_flush()

    spans = exportador.get_finished_spans()
    problemas = conferir_evento(spans, trace_inesperado, marcador, "ValueError", "erro inesperado")
    problemas += conferir_evento(spans, trace_tardio, marcador, "ValueError", "erro após a resposta")
    if corpo_500 != "Internal Server Error":
        problemas.append("erro inesperado: corpo da resposta 500 mudou")
    if corpo_tardio != {}:
        problemas.append("erro após a resposta: corpo da resposta 200 mudou")
    problemas += conferir_evento(
        spans, trace_openai, OpenAILocal.marcador, "BadRequestError", "OpenAI", somente_tipo=True,
    )
    spans_openai_incompleto = [span for span in spans if span.name == "openai.chat"]
    problemas += conferir_evento(
        spans_openai_incompleto, trace_openai_incompleto, "NoneType", "AttributeError",
        "resposta incompleta da OpenAI", somente_tipo=True,
    )
    linhas = [interpretar(linha) for linha in logs_openai.splitlines()]
    problemas += conferir_falha(linhas, "ERROR", {"error_type": "BadRequestError"})
    if OpenAILocal.marcador in logs_openai:
        problemas.append("OpenAI: marcador da mensagem presente no log")
    exportados = [registro.log_record for registro in exportador_logs.get_finished_logs()]
    linhas_console = [interpretar(linha) for linha in saida.getvalue().splitlines()]
    if any(linha.nivel == "ERROR" and linha.dados.get("logger") == "uvicorn.error" for linha in linhas_console):
        problemas.append("uvicorn repetiu o registro do erro inesperado")
    problemas += conferir_falha(
        [linha for linha in linhas_console if linha.campos.get("trace_id") == trace_inesperado],
        "ERROR", {"route": "/api/conferencia/{id}", "status": "500", "error_type": "ValueError"},
    )
    for trace_id in (trace_inesperado, trace_tardio, trace_biblioteca):
        console = [linha for linha in linhas_console if linha.campos.get("trace_id") == trace_id]
        otlp = [registro for registro in exportados if registro.trace_id == int(trace_id, 16)]
        pilhas = [linha.dados.get("stack_trace", "") for linha in console if linha.nivel == "ERROR"]
        pilhas_otlp = [registro.attributes.get("stack_trace", "") for registro in otlp if registro.severity_text == "ERROR"]
        for destino, pilhas_destino in (("console", pilhas), ("OTLP", pilhas_otlp)):
            if len(pilhas_destino) != 1 or not all(
                "SyntaxError" in pilha and "ValueError" in pilha and "in erro_encadeado" in pilha
                and 'File "' in pilha and ", line " in pilha for pilha in pilhas_destino
            ):
                problemas.append(f"{destino}: esperada uma pilha com as duas exceções e seus locais")
    if any(linha.nivel == "WARN" and linha.dados.get("stack_trace") for linha in linhas_console):
        problemas.append("console: advertência de biblioteca contém pilha")
    if any(registro.severity_text == "WARN" and registro.attributes.get("stack_trace") for registro in exportados):
        problemas.append("OTLP: advertência de biblioteca contém pilha")
    segredos = (marcador, MARCADOR_PILHA, OpenAILocal.marcador)
    if any(segredo in saida.getvalue() for segredo in segredos):
        problemas.append("marcador presente no console")
    if any(
        segredo in str(registro.body) or segredo in str(registro.attributes)
        for registro in exportados for segredo in segredos
    ):
        problemas.append("marcador da mensagem presente nos logs exportados")
    print(json.dumps(problemas))


if __name__ == "__main__":
    main()
