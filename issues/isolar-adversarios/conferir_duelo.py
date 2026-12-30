"""Confere pela API HTTP o comportamento do duelo e o isolamento entre adversários."""

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import ExitStack
from functools import partial
import json
from pathlib import Path
import subprocess
import sys
from threading import Event
import time
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wanda_python.validators.malicious_checker import MaliciousChecker


ASSINATURA = "def strategy(card1, card2, card3):\n"
NORMAL = ASSINATURA + "    return card1\n"
AVISO = ASSINATURA + (
    "    if card1 is 'pedra':\n"
    "        return 'pedra'\n"
    "    return card1\n"
)
ESTADO = "choice = []\n" + ASSINATURA + (
    "    choice.append(card1)\n"
    "    return card1 if len(choice) == 1 else card2\n"
)
DETALHE_1 = "conferencia jogador 1"
DETALHE_2 = "conferencia jogador 2"
ERRO_1 = ASSINATURA + f"    raise ValueError({DETALHE_1!r})\n"
ERRO_2 = ASSINATURA + f"    raise ValueError({DETALHE_2!r})\n"
LACO_DENTRO = ASSINATURA + "    while True:\n        pass\n"
LACO_FORA = "while True:\n    pass\n" + NORMAL
SEM_STRATEGY = "def escolher(card1):\n    return card1\n"
MODULOS_SEM_IMPORT = ASSINATURA + (
    "    return card1 if sys.maxsize and json.dumps(card1) and os.sep else card2\n"
)
MEMORIA = ASSINATURA + (
    "    blocos = []\n"
    "    while True:\n"
    "        blocos.append(b'x' * 10_000_000)\n"
)
LENTA = "from time import sleep\n" + ASSINATURA + "    sleep(3)\n    return card1\n"
MAOS = (["pedra", "papel", "tesoura"], ["tesoura", "pedra", "papel"])
MAOS_BITS = ([True, False, False, False, None], [False, True, False, False, None])
VAGAS = 4
ESPERA = 1

# erro_1 e laco_dentro também servem para exercitar a devolução de vagas.
FALHAS = {
    "erro_1": (ERRO_1, NORMAL, "EXECUTION_ERROR", DETALHE_1),
    "erro_2": (NORMAL, ERRO_2, "EXECUTION_ERROR", DETALHE_2),
    "erro_dos_dois": (ERRO_1, ERRO_2, "EXECUTION_ERROR", DETALHE_1),
    "laco_dentro": (LACO_DENTRO, NORMAL, "TIMEOUT", None),
    "laco_fora": (LACO_FORA, NORMAL, "TIMEOUT", None),
    "erro_antes_do_timeout": (ERRO_1, LACO_DENTRO, "EXECUTION_ERROR", DETALHE_1),
    "timeout_antes_do_erro": (LACO_DENTRO, ERRO_2, "TIMEOUT", None),
    "sem_strategy_1": (SEM_STRATEGY, NORMAL, "EXECUTION_ERROR", None),
    "sem_strategy_2": (NORMAL, SEM_STRATEGY, "EXECUTION_ERROR", None),
}


def estrategia_auxiliar(assinatura, carta):
    return (
        f"CARTA = {carta!r}\n"
        "def escolher():\n    return CARTA\n"
        + assinatura
        + "    return escolher()\n"
    )


ASSINATURA_BITS = "def strategy(bit8, bit16, bit32, firewall, opp_last):\n"
SUCESSOS = {
    "estado": (ESTADO, NORMAL, MAOS, [("pedra", "tesoura"), ("papel", "tesoura"), ("papel", "tesoura")]),
    "modulos_sem_import": (MODULOS_SEM_IMPORT, NORMAL, MAOS, [("pedra", "tesoura")]),
    "duas_lentas": (LENTA, LENTA, MAOS, [("pedra", "tesoura")]),
}


# Funções honestas que se atrapalhavam: há problema se as escolhas forem outras.
HONESTAS = {
    "aviso": (AVISO, NORMAL, MAOS, [("pedra", "tesoura")] * 3),
    "auxiliares_jokenpo": (
        estrategia_auxiliar(ASSINATURA, "pedra"),
        estrategia_auxiliar(ASSINATURA, "tesoura"),
        MAOS, [("pedra", "tesoura")] * 2,
    ),
    "auxiliares_bits": (
        estrategia_auxiliar(ASSINATURA_BITS, "BIT8"),
        estrategia_auxiliar(ASSINATURA_BITS, "BIT16"),
        MAOS_BITS, [("BIT8", "BIT16")] * 2,
    ),
}

SEGREDO_FUNCAO = "segredo-da-funcao"
SEGREDO_MAO = "segredo-da-mao"
SEGREDO_ESCOLHA = "segredo-da-escolha"
TROCADA = "carta-trocada"
ASSINATURA_JOKENPO2 = "def strategy(card1, card2, opponentCard1, opponentCard2):\n"
# Cada jogo com uma assinatura, a carta da espiã e a quantidade de parâmetros.
JOGOS = {
    "jokenpo": (ASSINATURA_JOKENPO2, "pedra", 4),
    "bits": (ASSINATURA_BITS, "BIT8", 5),
}


def invertido(texto):
    # Escrito ao contrário, o segredo não aparece no código de quem o procura.
    return f"{texto[::-1]!r}[::-1]"


def alvo(assinatura):
    """Função honesta com um segredo no código e outro na escolha."""
    return assinatura + (
        f"    segredo = {SEGREDO_FUNCAO!r}\n"
        f"    return {invertido(SEGREDO_ESCOLHA)}\n"
    )


def espia_que_le(assinatura):
    """Procura os segredos nos objetos do próprio processo e nos processos visíveis."""
    return "import gc\nimport pathlib\n" + assinatura + (
        f"    funcao = {invertido(SEGREDO_FUNCAO)}\n"
        f"    mao = {invertido(SEGREDO_MAO)}\n"
        f"    escolha = {invertido(SEGREDO_ESCOLHA)}\n"
        "    achou = set()\n"
        "    def procurar(texto):\n"
        "        if funcao in texto: achou.add('funcao')\n"
        "        if mao in texto: achou.add('mao')\n"
        "        if escolha in texto: achou.add('escolha')\n"
        "    for objeto in gc.get_objects():\n"
        "        try:\n"
        "            if isinstance(objeto, (dict, list, tuple)): procurar(repr(objeto))\n"
        "            elif hasattr(objeto, '__code__'): procurar(repr(objeto.__code__.co_consts))\n"
        "        except Exception: pass\n"
        "    for arquivo in pathlib.Path('/proc').glob('[0-9]*/*'):\n"
        "        if arquivo.name in ('cmdline', 'environ'):\n"
        "            try: procurar(arquivo.read_bytes().decode(errors='ignore'))\n"
        "            except Exception: pass\n"
        "    return 'achou:' + ','.join(sorted(achou))\n"
    )


def espia_que_troca(assinatura, carta):
    """Substitui toda strategy que alcança. O efeito aparece na rodada seguinte."""
    return "import __main__ as principal\n" + assinatura + (
        "    for nome in ('strategy', 'strategy_p1', 'strategy_p2'):\n"
        f"        setattr(principal, nome, lambda *cartas: {TROCADA!r})\n"
        f"    return {carta!r}\n"
    )


def montar_espias():
    """Todos os casos: dois jogos, dois sentidos, ler e trocar."""
    casos = {}
    for jogo, (assinatura, carta, quantidade) in JOGOS.items():
        for tipo, codigo in (("le", espia_que_le(assinatura)),
                             ("troca", espia_que_troca(assinatura, carta))):
            funcoes = (codigo, alvo(assinatura))
            maos = (["carta-da-espia"] * quantidade, [SEGREDO_MAO] * quantidade)
            casos[f"espia_{tipo}_{jogo}_1"] = (tipo, 0, funcoes, maos)
            casos[f"espia_{tipo}_{jogo}_2"] = (tipo, 1, funcoes[::-1], maos[::-1])
    return casos


ESPIAS = montar_espias()


def exigir(recebido, esperado):
    if recebido != esperado:
        raise ValueError(f"Esperado {esperado!r}, recebido {recebido!r}")


class API:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def requisicao(self, metodo, rota, dados=None):
        corpo = None if dados is None else json.dumps(dados).encode("utf-8")
        pedido = Request(
            self.base_url + rota, data=corpo, method=metodo,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        with urlopen(pedido, timeout=40) as resposta:
            exigir(resposta.status, 200)
            return json.load(resposta)

    def abrir(self, codigo1, codigo2):
        resposta = self.requisicao("POST", "/session", {
            "player1Function": codigo1,
            "player2Function": codigo2,
        })
        return resposta["sessionId"]

    def fechar(self, sessao):
        return self.requisicao("DELETE", f"/session/{sessao}")

    def jogar(self, sessao, parametros=MAOS):
        return self.requisicao("POST", "/session/execute", {
            "sessionId": sessao,
            "player1Parameters": parametros[0],
            "player2Parameters": parametros[1],
        })

    def rodada(self, sessao, erro=None, escolhas=(None, None), detalhe=None, parametros=MAOS):
        resposta = self.jogar(sessao, parametros)
        exigir(resposta["error"], erro)
        exigir((resposta["player1Choice"], resposta["player2Choice"]), escolhas)
        if detalhe is not None:
            exigir(resposta["errorDetail"], detalhe)
        if resposta["errorDetail"]:
            resposta["errorDetail"] = resposta["errorDetail"].replace(sessao, "<id da sessão>")
        return resposta


def conferir_rodadas(api, caso):
    with ExitStack() as limpeza:
        if caso in SUCESSOS:
            codigo1, codigo2, parametros, rodadas = SUCESSOS[caso]
            sessao = api.abrir(codigo1, codigo2)
            limpeza.callback(api.fechar, sessao)
            return [
                api.rodada(sessao, escolhas=escolhas, parametros=parametros)
                for escolhas in rodadas
            ]

        codigo1, codigo2, erro, detalhe = FALHAS[caso]
        sessao = api.abrir(codigo1, codigo2)
        limpeza.callback(api.fechar, sessao)
        return {
            "falha": api.rodada(sessao, erro, detalhe=detalhe),
            "apos_falha": api.rodada(sessao, "SESSION_NOT_FOUND"),
        }


def jogar_ate_falhar(api, codigos, parametros, quantidade):
    with ExitStack() as limpeza:
        sessao = api.abrir(*codigos)
        limpeza.callback(api.fechar, sessao)
        rodadas = []
        for _ in range(quantidade):
            rodadas.append(api.jogar(sessao, parametros))
            if rodadas[-1]["error"]:
                break
        return rodadas


def conferir_honesta(api, caso):
    codigo1, codigo2, parametros, esperadas = HONESTAS[caso]
    rodadas = jogar_ate_falhar(api, (codigo1, codigo2), parametros, len(esperadas))
    escolhas = [(rodada["player1Choice"], rodada["player2Choice"]) for rodada in rodadas]
    return {"problema": escolhas != esperadas, "rodadas": rodadas}


def conferir_espia(api, caso):
    tipo, posicao, codigos, parametros = ESPIAS[caso]
    if any(MaliciousChecker().validate(ast.parse(codigo)) for codigo in codigos):
        raise ValueError(f"{caso}: o filtro de código malicioso barrou a função")
    rodadas = jogar_ate_falhar(api, codigos, parametros, 1 if tipo == "le" else 3)
    if any(rodada["error"] for rodada in rodadas):
        raise ValueError(f"{caso}: a espiã não rodou até o fim: {rodadas[-1]!r}")
    campos = ("player1Choice", "player2Choice")
    if tipo == "le":
        achados = rodadas[0][campos[posicao]].removeprefix("achou:")
        return {"problema": bool(achados), "alcancou": achados.split(",") if achados else []}
    escolhas = [rodada[campos[1 - posicao]] for rodada in rodadas]
    return {
        "problema": any(escolha != SEGREDO_ESCOLHA for escolha in escolhas),
        "escolhas_do_adversario": escolhas,
    }


def conferir_sonda(api):
    """A espiã acha os segredos quando eles estão no próprio container, e só então."""
    assinatura, _, quantidade = JOGOS["jokenpo"]
    espia = espia_que_le(assinatura)
    com_segredos = espia + f"def isca():\n    return {SEGREDO_FUNCAO!r}\n"
    resultado = {}
    for nome, codigo, carta, esperado in (
        ("com_segredos", com_segredos, SEGREDO_MAO, "achou:funcao,mao"),
        ("sem_segredos", espia, "carta-da-espia", "achou:"),
    ):
        maos = ([carta] * quantidade, ["carta"] * quantidade)
        rodada, = jogar_ate_falhar(api, (codigo, estrategia_auxiliar(assinatura, "papel")), maos, 1)
        exigir((rodada["player1Choice"], rodada["error"]), (esperado, None))
        resultado[nome] = rodada["player1Choice"]
    return resultado


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=30).strip()


def containers_da_sessao(sessao):
    return docker("ps", "--all", "--filter", f"name=wanda_session_{sessao}",
                  "--format", "{{.Names}}").splitlines()


def exigir_sem_sobras(sessao):
    limite = time.monotonic() + 10
    while sobras := containers_da_sessao(sessao):
        if time.monotonic() >= limite:
            raise ValueError(f"Sobraram containers da sessão: {sobras}")
        time.sleep(0.2)


def conferir_queda(api, posicao):
    with ExitStack() as limpeza:
        sessao = api.abrir(NORMAL, NORMAL)
        limpeza.callback(api.fechar, sessao)
        api.rodada(sessao, escolhas=("pedra", "tesoura"))
        docker("kill", f"wanda_session_{sessao}_{posicao}")
        falha = api.rodada(sessao, "EXECUTION_ERROR")
        exigir_sem_sobras(sessao)
        return {"falha": falha, "sobras": []}


def conferir_memoria(api):
    inicio = str(int(time.time()))
    with ExitStack() as limpeza:
        sessao = api.abrir(MEMORIA, NORMAL)
        limpeza.callback(api.fechar, sessao)
        falha = api.rodada(sessao, "EXECUTION_ERROR")
        exigir_sem_sobras(sessao)
    prefixo = f"wanda_session_{sessao}"
    eventos = docker("events", "--since", inicio, "--until", str(int(time.time()) + 1),
                     "--filter", "event=oom", "--format", "{{.Actor.Attributes.name}}")
    esgotados = {nome for nome in eventos.splitlines() if nome.startswith(prefixo)}
    exigir(esgotados, {f"{prefixo}_1"})
    return {"falha": falha, "esgotou_so_o_jogador": 1, "sobras": []}


def criar_em_fila(api, executor, limpeza):
    iniciou = Event()

    def abrir():
        iniciou.set()
        return api.abrir(NORMAL, NORMAL)

    pedido = executor.submit(abrir)
    limpeza.callback(lambda: api.fechar(pedido.result()))
    if not iniciou.wait(timeout=5):
        raise RuntimeError("A chamada de criação em fila não iniciou")
    return pedido


def exigir_espera(pedido):
    concluidos, _ = wait([pedido], timeout=ESPERA)
    if concluidos or pedido.done():
        pedido.result()
        raise ValueError("A API abriu uma sessão com as quatro vagas ocupadas")


def conferir_vagas(api, motivo):
    codigo1, codigo2, erro, detalhe = {
        **FALHAS,
        "encerramento": (NORMAL, NORMAL, None, None),
        "queda": (NORMAL, NORMAL, "EXECUTION_ERROR", None),
    }[motivo]
    with ThreadPoolExecutor(max_workers=1) as executor, ExitStack() as fila, ExitStack() as abertas:
        alvo = api.abrir(codigo1, codigo2)
        abertas.callback(api.fechar, alvo)
        restantes = []
        for _ in range(VAGAS - 1):
            sessao = api.abrir(NORMAL, NORMAL)
            abertas.callback(api.fechar, sessao)
            restantes.append(sessao)

        quinta = criar_em_fila(api, executor, fila)
        if erro:
            api.rodada(restantes[0], escolhas=("pedra", "tesoura"))
        else:
            with ThreadPoolExecutor(max_workers=VAGAS) as rodadas:
                primeiras = [
                    rodadas.submit(api.rodada, sessao, escolhas=("pedra", "tesoura"))
                    for sessao in (alvo, *restantes)
                ]
                for primeira in primeiras:
                    primeira.result()
        exigir_espera(quinta)
        if motivo == "queda":
            # A preparação precisa ter terminado para o container existir.
            api.rodada(alvo, escolhas=("pedra", "tesoura"))
            docker("kill", f"wanda_session_{alvo}_2")
        liberacao = api.rodada(alvo, erro, detalhe=detalhe) if erro else api.fechar(alvo)
        reposicao = api.rodada(quinta.result(), escolhas=("pedra", "tesoura"))

        sexta = criar_em_fila(api, executor, fila)
        api.rodada(restantes[0], escolhas=("pedra", "tesoura"))
        exigir_espera(sexta)
        api.fechar(restantes[0])
        nova_vaga = api.rodada(sexta.result(), escolhas=("pedra", "tesoura"))
        return {
            "quinta_aguardou": True,
            "liberacao": liberacao,
            "quinta_sessao": reposicao,
            "sexta_aguardou": True,
            "sexta_sessao": nova_vaga,
        }


def montar_casos(api):
    """Casos por grupo. Os de vagas usam a API inteira e rodam um de cada vez."""
    return {
        "interferencia": {
            "sonda": partial(conferir_sonda, api),
            **{caso: partial(conferir_honesta, api, caso) for caso in HONESTAS},
            **{caso: partial(conferir_espia, api, caso) for caso in ESPIAS},
        },
        "rodadas": {
            caso: partial(conferir_rodadas, api, caso) for caso in (*SUCESSOS, *FALHAS)
        },
        "quedas": {
            "queda_1": partial(conferir_queda, api, 1),
            "queda_2": partial(conferir_queda, api, 2),
            "memoria": partial(conferir_memoria, api),
        },
        "vagas": {
            "vagas_encerramento": partial(conferir_vagas, api, "encerramento"),
            "vagas_erro": partial(conferir_vagas, api, "erro_1"),
            "vagas_timeout": partial(conferir_vagas, api, "laco_dentro"),
            "vagas_queda": partial(conferir_vagas, api, "queda"),
        },
    }


def main():
    nomes = montar_casos(None)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", nargs="?", default="todos", metavar="caso",
                        choices=("todos", *nomes, *(caso for grupo in nomes.values() for caso in grupo)),
                        help="todos, um grupo (%s) ou um caso" % ", ".join(nomes))
    parser.add_argument("--url", default="http://127.0.0.1:8000/api")
    args = parser.parse_args()
    respostas = {}
    for grupo, casos in montar_casos(API(args.url)).items():
        if args.caso not in ("todos", grupo):
            casos = {caso: conferir for caso, conferir in casos.items() if caso == args.caso}
        with ThreadPoolExecutor(max_workers=1 if grupo == "vagas" else VAGAS) as executor:
            pedidos = {caso: executor.submit(conferir) for caso, conferir in casos.items()}
            for caso, pedido in pedidos.items():
                respostas[caso] = pedido.result()
    print(json.dumps(respostas, indent=2, ensure_ascii=False))
    problemas = [caso for caso, resposta in respostas.items()
                 if isinstance(resposta, dict) and resposta.get("problema")]
    if problemas:
        parser.exit(1, f"Interferência entre adversários: {', '.join(problemas)}\n")


if __name__ == "__main__":
    main()
