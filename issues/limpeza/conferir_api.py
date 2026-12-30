"""Registra ou compara as respostas HTTP do Wanda no container do serviço."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from difflib import unified_diff
from itertools import product
import json
import os
from pathlib import Path
import socket
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE_URL = "http://127.0.0.1:8000/api"
REFERENCIA = Path(__file__).with_name("respostas-atuais.json")
IA_PREENCHIDA = "<texto da IA preenchido>"

FUNCOES = {
    "jokenpo1": ("JOKENPO", "card1, card2, card3", "return card1"),
    "jokenpo2": ("JOKENPO", "card1, card2, opponentCard1, opponentCard2", "return card1"),
    "bits": (
        "BITS",
        "bit8, bit16, bit32, firewall, opp_last",
        'if bit8:\n        return "BIT8"\n'
        '    if bit16:\n        return "BIT16"\n'
        '    if bit32:\n        return "BIT32"\n'
        '    return "FIREWALL"',
    ),
}
ROTAS = ("feedback", "run", "validate")
CENARIOS = (
    "correta", "erro_execucao", "laco_infinito", "erro_sintaxe",
    "assinatura_errada", "import_proibido",
)


def codigo(funcao, cenario):
    _, parametros, retorno = FUNCOES[funcao]
    cabecalho = f"def strategy({parametros}):\n"
    return {
        "correta": cabecalho + f"    {retorno}\n",
        "erro_execucao": cabecalho + '    raise ValueError("Erro proposital da conferência")\n',
        "laco_infinito": cabecalho + "    while True:\n        pass\n",
        "erro_sintaxe": f"def strategy({parametros})\n    return None\n",
        "assinatura_errada": "def strategy():\n    return None\n",
        "import_proibido": "import os\n" + cabecalho + f"    {retorno}\n",
    }[cenario]


def requisicao(metodo, rota, dados=None):
    corpo = json.dumps(dados).encode("utf-8") if dados is not None else None
    pedido = Request(
        BASE_URL + rota, data=corpo, method=metodo,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        resposta = urlopen(pedido, timeout=90)
    except HTTPError as erro:
        resposta = erro
    with resposta:
        texto = resposta.read().decode("utf-8")
        return {
            "status": resposta.status,
            "corpo": json.loads(texto) if resposta.headers.get_content_type() == "application/json" else texto,
        }


def exigir_campo_ia(valor, campo, caso):
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{caso}: o campo {campo} gerado pela IA veio vazio ou inválido")
    return IA_PREENCHIDA


def conferir_funcao(rotas_funcoes_cenarios):
    rota, funcao, cenario = rotas_funcoes_cenarios
    caso = f"{rota}/{funcao}/{cenario}"
    resposta = requisicao("POST", f"/{rota}", {
        "code": codigo(funcao, cenario),
        "assistantStyle": "SUCCINCT",
        "functionName": funcao,
        "gameName": FUNCOES[funcao][0],
    })
    if resposta["status"] != 200:
        raise ValueError(f"{caso}: HTTP {resposta['status']}, esperado 200")

    corpo = resposta["corpo"]
    usa_ia = (
        cenario == "erro_sintaxe"
        or (rota == "feedback" and cenario in {"correta", "erro_execucao", "laco_infinito"})
        or (rota == "run" and cenario in {"correta", "erro_execucao"})
        or (rota == "validate" and cenario == "erro_execucao")
    )
    if usa_ia:
        if rota == "run" and funcao != "bits" and cenario == "correta":
            # O Jokenpô coloca cabeçalho e tabela fixos antes da avaliação da IA.
            cabecalho, separador, resto = corpo["answer"].partition("\n\n")
            tabela, fim_tabela, texto_ia = resto.partition("\n\n")
            corpo["answer"] = (
                cabecalho + separador + tabela + fim_tabela
                + exigir_campo_ia(texto_ia, "answer", caso)
            )
        else:
            corpo["answer"] = exigir_campo_ia(corpo["answer"], "answer", caso)
        corpo["thought"] = exigir_campo_ia(corpo["thought"], "thought", caso)
    return caso, resposta


def executar_rodada(sessao, parametros, erro_esperado):
    resposta = requisicao("POST", "/session/execute", {
        "sessionId": sessao,
        "player1Parameters": parametros,
        "player2Parameters": parametros,
    })
    if resposta["status"] != 200 or resposta["corpo"].get("error") != erro_esperado:
        raise ValueError(
            f"Rodada: HTTP {resposta['status']}, resposta {resposta['corpo']!r}, "
            f"esperado HTTP 200 e error={erro_esperado!r}"
        )
    detalhe = resposta["corpo"]["errorDetail"]
    if erro_esperado == "SESSION_NOT_FOUND" and detalhe:
        resposta["corpo"]["errorDetail"] = detalhe.replace(sessao, "<id da sessão>")
    return resposta


def conferir_sessao(caso_sessao):
    funcao, parametros, escolha, cenario, erro = caso_sessao
    caso = f"session/{funcao}/{cenario}"
    if cenario == "inexistente":
        rodada = executar_rodada("sessao-inexistente-conferencia", parametros, erro)
        return caso, {"rodada": rodada}

    criacao = requisicao("POST", "/session", {
        "player1Function": codigo(funcao, cenario),
        "player2Function": codigo(funcao, "correta"),
    })
    if criacao["status"] != 200:
        raise ValueError(f"{caso}: criação retornou HTTP {criacao['status']}")
    sessao = criacao["corpo"]["sessionId"]
    if not isinstance(sessao, str) or not sessao.strip():
        raise ValueError(f"{caso}: sessionId vazio ou inválido")
    criacao["corpo"]["sessionId"] = "<id da sessão>"
    try:
        aguardar_container_da_sessao(sessao)
        rodada = executar_rodada(sessao, parametros, erro)
        if erro is None and [rodada["corpo"][f"player{i}Choice"] for i in (1, 2)] != [escolha, escolha]:
            raise ValueError(f"{caso}: escolhas inesperadas em {rodada['corpo']!r}")
        encerrada_automaticamente = (
            executar_rodada(sessao, parametros, "SESSION_NOT_FOUND") if erro else None
        )
    finally:
        encerramento = requisicao("DELETE", f"/session/{sessao}")
        if encerramento["status"] != 200:
            raise ValueError(f"{caso}: encerramento retornou HTTP {encerramento['status']}")
    depois = executar_rodada(sessao, parametros, "SESSION_NOT_FOUND")
    resultado = {"criacao": criacao, "rodada": rodada, "encerramento": encerramento, "apos_delete": depois}
    if encerrada_automaticamente is not None:
        resultado["apos_erro"] = encerrada_automaticamente
    return caso, resultado


def verificar_containers_de_sessao(etapa, espera=0):
    limite = time.monotonic() + espera
    while True:
        nomes = subprocess.check_output(
            ["docker", "ps", "--all", "--filter", "name=wanda_session_", "--format", "{{.Names}}"],
            text=True,
        ).splitlines()
        if not nomes:
            return
        if time.monotonic() >= limite:
            raise ValueError(f"Containers de sessão encontrados {etapa}: {', '.join(nomes)}")
        time.sleep(0.25)


def aguardar_container_da_sessao(sessao):
    # A criação responde antes de o Docker concluir a partida do container.
    nome = f"wanda_session_{sessao}"
    par = (f"{nome}_1", f"{nome}_2")
    limite = time.monotonic() + 30
    while True:
        ativos = subprocess.check_output(
            ["docker", "ps", "--filter", f"name={nome}", "--format", "{{.Names}}"],
            text=True,
        ).splitlines()
        if all(jogador in ativos for jogador in par):
            return par
        if nome in ativos:
            return (nome,)
        if time.monotonic() >= limite:
            raise ValueError(f"O container {nome} não chegou a iniciar")
        time.sleep(0.25)


def aguardar_api():
    limite = time.monotonic() + 15
    while True:
        try:
            with socket.create_connection(("127.0.0.1", 8000), timeout=1):
                return
        except ConnectionRefusedError:
            if time.monotonic() >= limite:
                raise
            time.sleep(0.25)


def coletar():
    sessoes = [
        (funcao, parametros, escolha, cenario, erro)
        for funcao, parametros, escolha in (
            ("jokenpo2", ["pedra", "papel", "tesoura", "pedra"], "pedra"),
            ("bits", [1, 1, 1, 1, None], "BIT8"),
        )
        for cenario, erro in (
            ("correta", None), ("erro_execucao", "EXECUTION_ERROR"),
            ("laco_infinito", "TIMEOUT"), ("inexistente", "SESSION_NOT_FOUND"),
        )
    ]
    limite = int(os.environ.get("WANDA_MAX_SESSIONS", "4"))
    if limite < 1:
        raise ValueError("WANDA_MAX_SESSIONS precisa ser maior que zero")
    verificar_containers_de_sessao("antes da conferência")
    aguardar_api()
    try:
        with ThreadPoolExecutor(max_workers=min(limite, 4)) as executor:
            validacoes = executor.map(conferir_funcao, product(ROTAS, FUNCOES, CENARIOS))
            rodadas = executor.map(conferir_sessao, sessoes)
            return dict(validacoes) | dict(rodadas)
    finally:
        # O daemon pode concluir a remoção automática após o DELETE responder.
        verificar_containers_de_sessao("depois da conferência", espera=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modo", choices=("registrar", "comparar"))
    args = parser.parse_args()

    if args.modo == "registrar" and REFERENCIA.exists():
        parser.error(f"{REFERENCIA.name} já existe")
    if args.modo == "comparar" and not REFERENCIA.is_file():
        parser.error(f"{REFERENCIA.name} não foi encontrada")
    if not os.environ.get("OPENAI_API_KEY"):
        parser.error("O container do Wanda precisa ter OPENAI_API_KEY configurada")

    try:
        casos = coletar()
        atual = json.dumps(casos, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.modo == "registrar":
            with REFERENCIA.open("x", encoding="utf-8", newline="\n") as arquivo:
                arquivo.write(atual)
            print(f"Referência gravada com {len(casos)} cenários. Nenhum container de sessão aberto.")
            return 0

        esperado = REFERENCIA.read_text(encoding="utf-8")
        if atual != esperado:
            print("".join(unified_diff(
                esperado.splitlines(keepends=True), atual.splitlines(keepends=True),
                fromfile=REFERENCIA.name, tofile="respostas desta execução",
            )), end="")
            return 1
        print(f"{len(casos)} cenários conferidos sem diferenças. Nenhum container de sessão aberto.")
        return 0
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as erro:
        parser.exit(1, f"Falha na conferência: {erro}\n")


if __name__ == "__main__":
    raise SystemExit(main())
