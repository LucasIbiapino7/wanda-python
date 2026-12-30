"""Confere respostas HTTP, limpeza e proteções de sessões sintéticas do Wanda."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "limpeza"))
import conferir_api as api


api.BASE_URL = "http://wanda-python:8000/api"
VOLUME = Path("/tmp/wanda_runner")
PARAMETROS = ["pedra", "papel", "tesoura", "pedra"]
FUNCAO = api.codigo("jokenpo2", "correta")
FUNCAO_COM_PRINT = FUNCAO.replace("    return", '    print("Olá, Wanda!")\n    return')
FUNCAO_GRANDE = FUNCAO + "# " + "x" * (65 * 1024) + "\n"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=45).strip()


def esperar(condicao, mensagem, segundos=15):
    limite = time.monotonic() + segundos
    while not condicao():
        if time.monotonic() >= limite:
            raise ValueError(mensagem)
        time.sleep(0.2)


def container_existe(nome, *, todos=True):
    estado = ("--all",) if todos else ()
    nomes = docker("ps", *estado, "--filter", f"name={nome}", "--format", "{{.Names}}")
    return nome in nomes.splitlines()


def api_disponivel():
    try:
        with socket.create_connection(("wanda-python", 8000), timeout=1):
            return True
    except OSError:
        return False


def encerrar(sessao):
    resposta = api.requisicao("DELETE", f"/session/{sessao}")
    if resposta["status"] != 200:
        raise ValueError(f"Encerramento da sessão retornou HTTP {resposta['status']}")
    return resposta


def remover_container_restante(nome):
    try:
        esperar(lambda: not container_existe(nome), "Container ainda presente", segundos=2)
    except ValueError:
        # Depois do reinício, a API pode perder a referência ao container.
        subprocess.run(
            ["docker", "rm", "--force", nome], capture_output=True, text=True, timeout=30,
        )
        esperar(lambda: not container_existe(nome), f"Container ainda presente: {nome}", segundos=5)


@contextmanager
def sessao_sintetica(funcao):
    resposta = api.requisicao("POST", "/session", {
        "player1Function": funcao,
        "player2Function": FUNCAO,
    })
    if resposta["status"] != 200:
        raise ValueError(f"Criação da sessão retornou HTTP {resposta['status']}")
    sessao = resposta["corpo"]["sessionId"]
    if not isinstance(sessao, str) or not re.fullmatch(r"[0-9a-f]{32}", sessao):
        raise ValueError("A criação retornou um identificador de sessão inválido")
    nome = f"wanda_session_{sessao}"
    arquivo = VOLUME / f"{nome}.py"
    try:
        esperar(lambda: container_existe(nome, todos=False), "Container da sessão não iniciou")
        yield sessao, nome, arquivo
    finally:
        try:
            encerrar(sessao)
        finally:
            try:
                remover_container_restante(nome)
            finally:
                arquivo.unlink(missing_ok=True)


def rodada(sessao, parametros=PARAMETROS, escolha=None):
    resposta = api.executar_rodada(sessao, parametros, None)
    corpo = resposta["corpo"]
    if [corpo["player1Choice"], corpo["player2Choice"]] != [escolha or parametros[0], parametros[0]]:
        raise ValueError("Escolhas inesperadas na rodada sintética")
    return resposta


def varias_rodadas():
    with sessao_sintetica(FUNCAO) as (sessao, _, _):
        return [
            rodada(sessao, [escolha, *PARAMETROS[1:]])
            for escolha in ("pedra", "papel", "tesoura")
        ]


def verificar_funcao(rota, funcao):
    resposta = api.requisicao("POST", f"/{rota}", {
        "code": funcao,
        "assistantStyle": "SUCCINCT",
        "functionName": "jokenpo2",
        "gameName": "JOKENPO",
    })
    if resposta["status"] != 200 or resposta["corpo"]["valid"] is not True:
        raise ValueError(f"/{rota} não aceitou a função sintética (HTTP {resposta['status']})")
    corpo = resposta["corpo"]
    if rota == "run":
        cabecalho, _, resto = corpo["answer"].partition("\n\n")
        tabela, _, texto_ia = resto.partition("\n\n")
        corpo["answer"] = "\n\n".join([
            cabecalho, tabela, api.exigir_campo_ia(texto_ia, "answer", rota),
        ])
        corpo["thought"] = api.exigir_campo_ia(corpo["thought"], "thought", rota)
    return resposta


def verificar_duelo(funcao, escolha=None):
    with sessao_sintetica(funcao) as (sessao, _, _):
        return rodada(sessao, escolha=escolha)


def verificar_sobras(cenario):
    funcoes = {
        "encerramento": FUNCAO,
        "erro": api.codigo("jokenpo2", "erro_execucao"),
        "timeout": api.codigo("jokenpo2", "laco_infinito"),
    }
    with sessao_sintetica(funcoes[cenario]) as (sessao, nome, arquivo):
        resultado = {"script_antes": arquivo.is_file()}
        if cenario == "encerramento":
            resultado["resposta"] = encerrar(sessao)
        else:
            erro = {"erro": "EXECUTION_ERROR", "timeout": "TIMEOUT"}[cenario]
            resultado["resposta"] = api.executar_rodada(sessao, PARAMETROS, erro)
        limite = time.monotonic() + 5
        while container_existe(nome) and time.monotonic() < limite:
            time.sleep(0.2)
        resultado["container_depois"] = container_existe(nome)
        resultado["script_depois"] = arquivo.is_file()
        return resultado


def verificar_reinicio():
    with sessao_sintetica(FUNCAO) as (sessao, nome, arquivo):
        outros = docker("ps", "--filter", "name=wanda_session_", "--format", "{{.Names}}")
        if outros.splitlines() != [nome]:
            raise ValueError("Use uma instância local dedicada para a conferência de reinício")
        antes = arquivo.is_file()
        docker("restart", "wanda-python")
        esperar(api_disponivel, "A API não voltou após o reinício")
        resposta = api.executar_rodada(sessao, PARAMETROS, "SESSION_NOT_FOUND")
        return {"script_antes": antes, "script_depois": arquivo.is_file(), "resposta": resposta}


def inspecionar_protecoes():
    campos = {
        "rede": ".HostConfig.NetworkMode",
        "somente_leitura": ".HostConfig.ReadonlyRootfs",
        "privilegiado": ".HostConfig.Privileged",
        "usuario": ".Config.User",
        "cap_drop": ".HostConfig.CapDrop",
        "security_opt": ".HostConfig.SecurityOpt",
        "memoria_bytes": ".HostConfig.Memory",
        "nano_cpus": ".HostConfig.NanoCpus",
        "pids": ".HostConfig.PidsLimit",
        "auto_remove": ".HostConfig.AutoRemove",
        "montagens": ".Mounts",
    }
    with sessao_sintetica(FUNCAO) as (_, nome, _):
        formato = "\n".join("{{json " + campo + "}}" for campo in campos.values())
        valores = map(json.loads, docker("inspect", "--format", formato, nome).splitlines())
        resultado = dict(zip(campos, valores, strict=True))
        resultado["montagens"] = [
            {chave: montagem[chave] for chave in ("Type", "Name", "Destination", "RW") if chave in montagem}
            for montagem in resultado["montagens"]
        ]
        return resultado


CASOS = {
    "duelo-varias-rodadas": varias_rodadas,
    "duelo-print": lambda: verificar_duelo(FUNCAO_COM_PRINT),
    "duelo-acento": lambda: verificar_duelo(FUNCAO.replace("return card1", 'return "ação"'), "ação"),
    "duelo-maior-64-kib": lambda: verificar_duelo(FUNCAO_GRANDE),
    "testar-print": lambda: verificar_funcao("run", FUNCAO_COM_PRINT),
    "testar-maior-64-kib": lambda: verificar_funcao("run", FUNCAO_GRANDE),
    "enviar-print": lambda: verificar_funcao("validate", FUNCAO_COM_PRINT),
    "enviar-maior-64-kib": lambda: verificar_funcao("validate", FUNCAO_GRANDE),
    "sobras-encerramento": lambda: verificar_sobras("encerramento"),
    "sobras-erro": lambda: verificar_sobras("erro"),
    "sobras-timeout": lambda: verificar_sobras("timeout"),
    "protecao-duelo": inspecionar_protecoes,
    "sobras-reinicio": verificar_reinicio,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", choices=["todos", *CASOS])
    args = parser.parse_args()
    casos = CASOS if args.caso == "todos" else {args.caso: CASOS[args.caso]}
    try:
        esperar(api_disponivel, "A API não está disponível")
        resultados = {nome: conferir() for nome, conferir in casos.items()}
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as erro:
        parser.exit(1, f"Falha na conferência: {erro}\n")
    print(json.dumps(resultados, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
