"""Confere o comportamento do duelo pela API HTTP."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import ExitStack
import json
from threading import Event
from urllib.request import Request, urlopen


ASSINATURA = "def strategy(card1, card2, card3):\n"
NORMAL = ASSINATURA + "    return card1\n"
AVISO = ASSINATURA + (
    "    if card1 is 'pedra':\n"
    "        return 'pedra'\n"
    "    return card1\n"
)
ESTADO = "rodadas = []\n" + ASSINATURA + (
    "    rodadas.append(card1)\n"
    "    return card1 if len(rodadas) == 1 else card2\n"
)
DETALHE_1 = "conferencia jogador 1"
DETALHE_2 = "conferencia jogador 2"
ERRO_1 = ASSINATURA + f"    raise ValueError({DETALHE_1!r})\n"
ERRO_2 = ASSINATURA + f"    raise ValueError({DETALHE_2!r})\n"
LACO_DENTRO = ASSINATURA + "    while True:\n        pass\n"
LACO_FORA = "while True:\n    pass\n" + NORMAL
SEM_STRATEGY = "def escolher(card1):\n    return card1\n"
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
    "duas_lentas": (LENTA, LENTA, MAOS, [("pedra", "tesoura")]),
}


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

    def rodada(self, sessao, erro=None, escolhas=(None, None), detalhe=None, parametros=MAOS):
        resposta = self.requisicao("POST", "/session/execute", {
            "sessionId": sessao,
            "player1Parameters": parametros[0],
            "player2Parameters": parametros[1],
        })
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
    codigo1, codigo2, erro, detalhe = FALHAS.get(motivo, (NORMAL, NORMAL, None, None))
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


def main():
    casos_vagas = {
        "vagas_encerramento": "encerramento",
        "vagas_erro": "erro_1",
        "vagas_timeout": "laco_dentro",
    }
    casos_rodada = (*SUCESSOS, *FALHAS)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", nargs="?", default="todos",
                        choices=("todos", *casos_rodada, *casos_vagas))
    parser.add_argument("--url", default="http://127.0.0.1:8000/api")
    args = parser.parse_args()
    api = API(args.url)
    respostas = {}
    if args.caso in casos_rodada:
        respostas[args.caso] = conferir_rodadas(api, args.caso)
    elif args.caso in casos_vagas:
        respostas[args.caso] = conferir_vagas(api, casos_vagas[args.caso])
    else:
        # Reserva a API inteira para os casos de vagas, depois das rodadas independentes.
        with ThreadPoolExecutor(max_workers=VAGAS) as executor:
            pedidos = {caso: executor.submit(conferir_rodadas, api, caso)
                       for caso in casos_rodada}
            for caso, pedido in pedidos.items():
                respostas[caso] = pedido.result()
        for caso, motivo in casos_vagas.items():
            respostas[caso] = conferir_vagas(api, motivo)
    print(json.dumps(respostas, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
