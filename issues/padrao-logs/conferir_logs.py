"""Confere os logs pela API HTTP do Wanda em Docker."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4


MAOS = (["pedra", "papel", "tesoura"], ["tesoura", "pedra", "papel"])
ASSINATURA = "def strategy(card1, card2, card3):\n"
NORMAL = ASSINATURA + "    return card1\n"
RODADAS = 4
ESPERA_LOG = 0.2  # O Docker pode receber a linha depois da resposta HTTP.
CHAVES_JSON = {"timestamp", "level", "logger", "message", "service", "trace_id", "span_id"}
NIVEIS = ("DEBUG", "INFO", "WARN", "WARNING", "ERROR", "CRITICAL")
TEXTO = re.compile(
    r"^\d{4}-\d\d-\d\d.*?\[(?P<trace_id>[^,]*),(?P<span_id>[^\]]*)\] "
    r"(?P<level>DEBUG|INFO|WARN(?:ING)?|ERROR|CRITICAL)\s+(?P<logger>\S+) - (?P<message>.*)$"
)
UVICORN = re.compile(r"^(?P<level>DEBUG|INFO|WARN(?:ING)?|ERROR|CRITICAL):\s+(?P<message>.*)$")
CAMPO = re.compile(r"\b([a-z_]+)=([^\s,]+)")


def instante():
    return datetime.now(timezone.utc).isoformat()


def aguardar_api(url):
    destino = urlsplit(url)
    endereco = (destino.hostname, destino.port or (443 if destino.scheme == "https" else 80))
    limite = time.monotonic() + 15
    while True:
        try:
            with socket.create_connection(endereco, timeout=1):
                return
        except OSError:
            if time.monotonic() >= limite:
                raise RuntimeError("API indisponível após 15 segundos") from None
            time.sleep(0.25)


def docker(*args):
    resultado = subprocess.run(
        ["docker", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        encoding="utf-8", errors="replace", timeout=30,
    )
    if resultado.returncode:
        raise RuntimeError(f"docker {args[0]} falhou (código {resultado.returncode})")
    return resultado.stdout


@dataclass
class Linha:
    dados: dict
    mensagem: str
    campos: dict
    json_valido: bool

    @property
    def nivel(self):
        nivel = self.dados.get("level", self.dados.get("levelname"))
        return nivel if nivel in NIVEIS else "desconhecido"

    @property
    def tem_trace(self):
        return self.dados.get("trace_id") not in (None, "", "0" * 32)


def interpretar(texto):
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError:
        dados = None
    if isinstance(dados, dict):
        mensagem = str(dados.get("message", ""))
        return Linha(dados, mensagem, dict(CAMPO.findall(mensagem)) | dados, True)
    formato = TEXTO.match(texto) or UVICORN.match(texto)
    dados = formato.groupdict() if formato else {}
    mensagem = dados.get("message", texto)
    return Linha(dados, mensagem, dict(CAMPO.findall(mensagem)) | dados, False)


def requisicao(url, metodo, rota, status, dados=None, trace_id=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if trace_id:
        headers["traceparent"] = f"00-{trace_id}-1234567890abcdef-01"
    corpo = json.dumps(dados).encode() if dados is not None else None
    pedido = Request(url + rota, data=corpo, method=metodo, headers=headers)
    try:
        resposta = urlopen(pedido, timeout=55)
    except HTTPError as erro:
        resposta = erro
    with resposta:
        if resposta.status != status:
            raise RuntimeError(f"{metodo} {rota}: HTTP {resposta.status}, esperado {status}")
        if resposta.headers.get_content_type() == "application/json":
            return json.load(resposta)
        return resposta.read().decode()


def pedido_validacao(codigo, funcao="bits"):
    return {
        "code": codigo, "assistantStyle": "SUCCINCT",
        "functionName": funcao, "gameName": "BITS",
    }


class Conferencia:
    def __init__(self, url, container, formato, nivel):
        self.pedir = partial(requisicao, url)
        self.container = container
        self.formato = formato
        self.nivel = nivel
        self.marcadores = {
            nome: f"wanda_conferencia_{nome}_{uuid4().hex}"
            for nome in ("codigo", "print", "erro", "retorno", "funcao")
        }

    def logs(self, desde):
        return docker("logs", "--since", desde, self.container)

    def linhas(self, desde, sessao=None):
        linhas = [interpretar(texto) for texto in self.logs(desde).splitlines()]
        if sessao is not None:
            return [linha for linha in linhas if linha.campos.get("session_id") == sessao]
        return linhas

    @contextmanager
    def sessao(self, codigo=NORMAL, trace_id=None):
        resposta = self.pedir("POST", "/session", 200, {
            "player1Function": codigo, "player2Function": NORMAL,
        }, trace_id=trace_id)
        sessao = resposta["sessionId"]
        if not re.fullmatch(r"[a-f0-9-]{32,36}", sessao):
            raise RuntimeError("Identificador da sessão fora do formato esperado")
        try:
            yield sessao
        finally:
            self.pedir("DELETE", f"/session/{sessao}", 200)

    def rodada(self, sessao, erro=None, escolha="pedra", maos=MAOS):
        resposta = self.pedir("POST", "/session/execute", 200, {
            "sessionId": sessao,
            "player1Parameters": maos[0], "player2Parameters": maos[1],
        })
        if resposta.get("error") != erro:
            raise RuntimeError("A rodada devolveu um código de erro diferente do esperado")
        if erro is None and (resposta["player1Choice"], resposta["player2Choice"]) != (escolha, "tesoura"):
            raise RuntimeError("A rodada devolveu escolhas diferentes das esperadas")

    def conferir_trace(self):
        desde = instante()
        trace_id = uuid4().hex
        with self.sessao(trace_id=trace_id) as sessao:
            registros = self.linhas(desde)
        faxineiro = [linha for linha in registros if "faxineiro" in linha.mensagem.lower()]
        linhas = [
            linha for linha in registros
            if linha not in faxineiro and (
                linha.campos.get("session_id") == sessao
                or str(linha.dados.get("logger", "")).startswith("wanda_python.")
            )
        ]
        problemas = []
        if not linhas or any(linha.dados.get("trace_id") != trace_id for linha in linhas):
            problemas.append("trace_id recebido ausente ou incorreto nas linhas da criação de sessão")
        return problemas

    def conferir_faxineiro(self):
        desde = instante()
        trace_id = uuid4().hex
        with self.sessao(trace_id=trace_id) as sessao:
            self.rodada(sessao)
            limite = time.monotonic() + 35
            while time.monotonic() < limite:
                linhas = [linha for linha in self.linhas(desde, sessao)
                          if "faxineiro" in linha.mensagem.lower()]
                if linhas:
                    if any(linha.tem_trace for linha in linhas):
                        return ["faxineiro registrou a sessão abandonada com trace_id de pedido"]
                    return []
                time.sleep(1)
        raise RuntimeError("faxineiro não registrou o abandono; use WANDA_MAX_SESSION_AGE=1 no serviço")

    def conferir_formato(self, desde):
        linhas = self.linhas(desde)
        if not linhas:
            return ["Docker não devolveu linhas para a janela da conferência"]
        problemas = []
        if self.formato == "json":
            invalidas = sum(not linha.json_valido for linha in linhas)
            incompletas = sum(linha.json_valido and not CHAVES_JSON <= linha.dados.keys() for linha in linhas)
            if invalidas or incompletas:
                problemas.append(f"JSON: {invalidas} linhas fora do formato e {incompletas} sem as chaves do padrão")
        else:
            invalidas = sum("trace_id" not in linha.dados or "span_id" not in linha.dados for linha in linhas)
            if invalidas:
                problemas.append(f"texto: {invalidas} linhas fora do formato com trace_id e span_id")
        if any(linha.nivel == "WARNING" for linha in linhas):
            problemas.append("nível WARNING em vez de WARN")
        if any(linha.dados.get("logger") == "uvicorn.access" or
               re.search(r'"(?:POST|DELETE) /api/\S+ HTTP/\d', linha.mensagem) for linha in linhas):
            problemas.append("log de acesso do uvicorn ativo")
        return problemas

    def falha_duelo(self, caso):
        marcador = self.marcadores["erro"]
        codigo, erro, nivel = {
            "tempo esgotado": (ASSINATURA + "    while True:\n        pass\n", "TIMEOUT", "INFO"),
            "exceção do aluno": (
                ASSINATURA + f"    raise ValueError({marcador[::-1]!r}[::-1])\n",
                "EXECUTION_ERROR", "INFO",
            ),
            "container derrubado": (
                "from time import sleep\n" + ASSINATURA
                + "    if card1 == 'papel':\n        sleep(4)\n    return card1\n",
                "EXECUTION_ERROR", "WARN",
            ),
        }[caso]
        with self.sessao(codigo) as sessao:
            desde = instante()
            if caso == "container derrubado":
                self.rodada(sessao)  # Confirma que os dois containers já receberam os scripts.
                desde = instante()
                maos_lentas = (["papel", "pedra", "tesoura"], MAOS[1])
                with ThreadPoolExecutor(max_workers=1) as executor:
                    em_andamento = executor.submit(self.rodada, sessao, erro, maos=maos_lentas)
                    time.sleep(0.5)  # A estratégia leva quatro segundos na rodada lenta.
                    if em_andamento.done():
                        raise RuntimeError("a rodada terminou antes da queda provocada")
                    docker("kill", f"wanda_session_{sessao}_1")
                    em_andamento.result()
            else:
                self.rodada(sessao, erro)
            problemas = conferir_falha(self.linhas(desde, sessao), nivel, {"session_id": sessao, "error_type": erro})
            antes_de_fechar = instante()
        if caso == "tempo esgotado" and any(
            linha.nivel in {"WARN", "WARNING"} for linha in self.linhas(antes_de_fechar, sessao)
        ):
            problemas.append("encerramento depois do tempo esgotado gerou aviso")
        return problemas

    def sessao_inexistente(self):
        desde = instante()
        sessao = uuid4().hex
        self.rodada(sessao, "SESSION_NOT_FOUND")
        return conferir_falha(self.linhas(desde, sessao), "ERROR", {
            "session_id": sessao, "error_type": "SESSION_NOT_FOUND",
        })

    def volume_rodadas(self):
        inicio = instante()
        volumes = []
        with self.sessao() as sessao:
            time.sleep(ESPERA_LOG)
            criacao = self.linhas(inicio, sessao)
            # A primeira rodada aguarda a entrega dos scripts aos containers.
            self.rodada(sessao)
            time.sleep(ESPERA_LOG)
            for _ in range(RODADAS):
                durante = instante()
                self.rodada(sessao)
                time.sleep(ESPERA_LOG)
                linhas = self.linhas(durante, sessao)
                volumes.append((
                    sum(linha.nivel == "INFO" for linha in linhas),
                    sum(linha.nivel == "DEBUG" for linha in linhas),
                ))
            antes_de_fechar = instante()
        debug_por_rodada = int(self.nivel == "DEBUG")
        problemas = []
        for numero, (info, debug) in enumerate(volumes, start=1):
            if info or debug != debug_por_rodada:
                problemas.append(
                    f"rodada {numero}: {info} INFO e {debug} DEBUG (esperado 0 INFO e {debug_por_rodada} DEBUG)"
                )
        for etapa, registros in (
            ("criação", criacao), ("encerramento", self.linhas(antes_de_fechar, sessao)),
        ):
            quantidade = sum(linha.nivel == "INFO" for linha in registros)
            if quantidade != 1:
                problemas.append(f"{etapa} gerou {quantidade} INFO (esperada 1)")
        return problemas

    def exercitar_validacao(self, rota):
        marcadores = self.marcadores
        codigo = (
            "def strategy(bit8, bit16, bit32, firewall, opp_last):\n"
            f"    if bit8 is 1:  # {marcadores['codigo']}\n"
            f"        print({marcadores['print'][::-1]!r}[::-1])\n"
            f"    if opp_last == 'BIT32':\n"
            f"        raise ValueError({marcadores['erro'][::-1]!r}[::-1])\n"
            f"    return {marcadores['retorno'][::-1]!r}[::-1]\n"
        )
        desde = instante()
        trace_id = uuid4().hex
        corpo = self.pedir("POST", rota, 200, pedido_validacao(codigo), trace_id=trace_id)
        if not {"valid", "answer", "thought"} <= corpo.keys():
            raise RuntimeError("Resposta de validação sem os campos do contrato")
        conclusoes = [
            linha for linha in self.linhas(desde)
            if linha.dados.get("trace_id") == trace_id and linha.nivel == "INFO"
            and "valid" in linha.campos
        ]
        campos_esperados = {"game": "BITS", "function": "bits", "valid": str(corpo["valid"])}
        if len(conclusoes) != 1 or any(
            conclusoes[0].campos.get(campo) != valor for campo, valor in campos_esperados.items()
        ):
            return ["esperada uma conclusao INFO com game, function e valid"]
        return []

    def exercitar_retorno_duelo(self):
        codigo = ASSINATURA + (
            f"    print({self.marcadores['print'][::-1]!r}[::-1])  # {self.marcadores['codigo']}\n"
            f"    return {self.marcadores['retorno'][::-1]!r}[::-1]\n"
        )
        with self.sessao(codigo) as sessao:
            desde = instante()
            self.rodada(sessao, escolha=self.marcadores["retorno"])
            return conferir_falha(self.linhas(desde, sessao), "INFO", {
                "session_id": sessao, "error_type": "EXECUTION_ERROR",
            })

    def exercitar_retorno_envio(self):
        codigo = "_wanda_type = 0\ndef strategy(bit8, bit16, bit32, firewall, opp_last):\n    return None\n"
        desde = instante()
        trace_id = uuid4().hex
        resposta = self.pedir("POST", "/validate", 200, pedido_validacao(codigo), trace_id=trace_id)
        if resposta != {"valid": True, "answer": "aceita", "thought": ""}:
            raise RuntimeError("O envio com retorno invalido deve continuar sendo aceito")
        linhas = [linha for linha in self.linhas(desde) if linha.dados.get("trace_id") == trace_id]
        return conferir_falha(linhas, "INFO", {"error_type": "EXECUTION_ERROR"})

    def exercitar_resultado_ilegivel(self):
        codigo = (
            "def strategy(bit8, bit16, bit32, firewall, opp_last):\n"
            "    print('null')\n"
            "    raise SystemExit(0)\n"
        )
        desde = instante()
        trace_id = uuid4().hex
        resposta = self.pedir("POST", "/run", 500, pedido_validacao(codigo), trace_id=trace_id)
        if resposta != "Internal Server Error":
            raise RuntimeError("O resultado ilegível alterou o corpo da resposta HTTP 500")
        linhas = [linha for linha in self.linhas(desde) if linha.dados.get("trace_id") == trace_id]
        return conferir_falha(linhas, "WARN", {"error_type": "UnreadableTestResult"})

    def exercitar_retorno_invalido(self, retorno, erro=None, escolha="BIT8"):
        codigo = ASSINATURA + f"    return {retorno}\n"
        with self.sessao(codigo) as sessao:
            desde = instante()
            self.rodada(sessao, erro=erro, escolha=escolha)
            return conferir_falha(self.linhas(desde, sessao), "INFO", {
                "session_id": sessao, "error_type": "EXECUTION_ERROR",
            })

    def pedido_recusado(self, rota, status, conferir_linhas=True):
        dados = pedido_validacao(f"# {self.marcadores['codigo']}\n" + NORMAL, self.marcadores["funcao"])
        if status == 422:
            del dados["assistantStyle"]
        desde = instante()
        resposta = self.pedir("POST", rota, status, dados)
        if status == 422 and resposta != {"detail": [
            {"type": "missing", "loc": ["body", "assistantStyle"], "msg": "Field required", "input": dados},
        ]}:
            raise RuntimeError("Corpo da resposta 422 mudou")
        if status == 500 and resposta != "Internal Server Error":
            raise RuntimeError("Corpo da resposta 500 mudou")
        if not conferir_linhas:
            return []
        time.sleep(ESPERA_LOG)
        linhas = self.linhas(desde)
        nivel, tipo = ("INFO", "RequestValidationError") if status == 422 else ("ERROR", "ValueError")
        problemas = conferir_falha(linhas, nivel, {
            "route": "/api" + rota, "status": str(status), "error_type": tipo,
        })
        if self.formato == "json":
            tem_pilha = any(
                linha.nivel == "ERROR" and linha.campos.get("error_type") == tipo
                and linha.dados.get("stack_trace") for linha in linhas
            )
        else:
            tem_pilha = any(re.search(r'File ".+", line \d+, in \S+', linha.mensagem) for linha in linhas)
        if status == 500 and not tem_pilha:
            problemas.append("stack_trace ausente na linha do erro inesperado")
        return problemas

    def conferir_traces_exportados(self):
        resultado = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("conferir_traces.py"))],
            capture_output=True, encoding="utf-8", timeout=30,
        )
        if resultado.returncode:
            raise RuntimeError("o processo com exportador de traces em memória falhou")
        return json.loads(resultado.stdout)


def conferir_falha(linhas, nivel, campos):
    falhas = [
        linha for linha in linhas
        if (linha.nivel in {"WARN", "WARNING", "ERROR", "CRITICAL"}
            or "error_type" in linha.campos or {"route", "status"} <= linha.campos.keys())
    ]
    niveis = ", ".join(linha.nivel for linha in falhas) or "nenhuma"
    problemas = []
    if len(falhas) != 1 or falhas[0].nivel != nivel:
        problemas.append(f"esperada 1 linha {nivel}, encontradas {len(falhas)} ({niveis})")
    if not any(all(str(linha.campos.get(chave)) == valor for chave, valor in campos.items()) for linha in falhas):
        problemas.append(f"campos esperados ausentes ou incorretos ({', '.join(campos)})")
    return problemas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grupo", nargs="?", default="todos", choices=("todos", "02", "03", "04"))
    parser.add_argument("--url", default="http://127.0.0.1:8000/api")
    parser.add_argument("--container", default="wanda-python")
    parser.add_argument("--formato", default=os.getenv("LOG_FORMAT") or "text", choices=("text", "json"))
    parser.add_argument("--nivel", default=os.getenv("LOG_LEVEL") or "INFO", choices=("INFO", "DEBUG"))
    parser.add_argument("--vagas", default=int(os.getenv("WANDA_MAX_SESSIONS", "4")), type=int)
    parser.add_argument("--faxineiro", action="store_true",
                        help="confere sessão abandonada em serviço com WANDA_MAX_SESSION_AGE=1")
    args = parser.parse_args()
    if args.vagas < 1:
        parser.error("--vagas deve ser maior que zero")
    if not re.fullmatch(r"[\w][\w.-]*", args.container):
        parser.error("--container deve ser um nome Docker válido")
    if args.faxineiro and args.grupo not in {"02", "todos"}:
        parser.error("--faxineiro faz parte do grupo 02")

    conferencia = Conferencia(args.url, args.container, args.formato, args.nivel)
    grupos = {"02", "03", "04"} if args.grupo == "todos" else {args.grupo}
    try:
        aguardar_api(args.url)
    except RuntimeError as erro:
        parser.exit(2, f"INCONCLUSIVO: {erro}\n")
    inicio = instante()
    cronometro = time.monotonic()
    problemas = 0
    inconclusivos = 0

    def relatar(nome, caso):
        nonlocal problemas, inconclusivos
        try:
            achados = caso()
        except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as erro:
            inconclusivos += 1
            detalhe = f" ({erro})" if isinstance(erro, RuntimeError) else ""
            print(f"INCONCLUSIVO {nome}: {type(erro).__name__}{detalhe}")
            return
        problemas += len(achados)
        for problema in achados:
            print(f"FALHA {nome}: {problema}")
        if not achados:
            print(f"OK {nome}")

    if "02" in grupos:
        relatar("02 / traceparent", conferencia.conferir_trace)
    # Os erros HTTP sem identificador de sessão usam janelas de log exclusivas.
    if grupos & {"03", "04"}:
        for rota in ("/feedback", "/run", "/validate"):
            if "04" in grupos:
                relatar(f"04 / função inexistente {rota}", partial(conferencia.pedido_recusado, rota, 500))
            else:
                relatar(f"03 / pedido com nome não validado {rota}",
                        partial(conferencia.pedido_recusado, rota, 500, conferir_linhas=False))
    if "04" in grupos:
        relatar("04 / pedido malformado", partial(conferencia.pedido_recusado, "/validate", 422))

    if "03" in grupos:
        casos = {
            caso: partial(conferencia.falha_duelo, caso)
            for caso in ("tempo esgotado", "exceção do aluno", "container derrubado")
        }
        casos.update({
            "sessão inexistente": conferencia.sessao_inexistente,
            "volume de rodadas": conferencia.volume_rodadas,
            "marcadores em duelo": conferencia.exercitar_retorno_duelo,
            "retorno invalido no envio": conferencia.exercitar_retorno_envio,
            "resultado ilegivel do teste": conferencia.exercitar_resultado_ilegivel,
            "carta de outro jogo": partial(conferencia.exercitar_retorno_invalido, "'BIT8'"),
            "resposta maior que o canal da rodada": partial(
                conferencia.exercitar_retorno_invalido, "'x' * 70000", "EXECUTION_ERROR",
            ),
            **{f"marcadores em {rota}": partial(conferencia.exercitar_validacao, rota)
               for rota in ("/feedback", "/run", "/validate")},
        })
        with ThreadPoolExecutor(max_workers=min(args.vagas, 4)) as executor:
            pedidos = {nome: executor.submit(caso) for nome, caso in casos.items()}
            for nome, pedido in pedidos.items():
                relatar(f"03 / {nome}", pedido.result)
    if "04" in grupos:
        relatar("04 / traces exportados", conferencia.conferir_traces_exportados)
    if args.faxineiro:
        relatar("02 / faxineiro de sessão abandonada", conferencia.conferir_faxineiro)
    if grupos & {"03", "04"}:
        def conferir_marcadores():
            logs = conferencia.logs(inicio)
            return [f"marcador sintético de {nome} apareceu nos logs"
                    for nome, marcador in conferencia.marcadores.items()
                    if marcador in logs or marcador[::-1] in logs]

        relatar("privacidade", conferir_marcadores)
    if "03" in grupos:
        def conferir_campos_antigos():
            antigos = {"nome", "erro", "excecao"}
            encontrados = {campo for linha in conferencia.linhas(inicio) for campo in antigos & linha.campos.keys()}
            return [f"campo antigo ainda nos logs ({campo})" for campo in sorted(encontrados)]

        relatar("03 / nomes dos campos", conferir_campos_antigos)
    if "02" in grupos:
        # Inclui as linhas de inicialização do uvicorn, fora da janela dos pedidos.
        def conferir_formato():
            desde = docker("inspect", "--format", "{{.State.StartedAt}}", args.container).strip()
            return conferencia.conferir_formato(desde)

        relatar("02 / formato", conferir_formato)
    print(f"{problemas} problema(s), {inconclusivos} caso(s) inconclusivo(s) em {time.monotonic() - cronometro:.1f}s")
    return 2 if inconclusivos else int(bool(problemas))


if __name__ == "__main__":
    sys.exit(main())
