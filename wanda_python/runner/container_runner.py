import subprocess
import uuid
import os
import json
import asyncio
import logging
import time

logger = logging.getLogger(__name__)

_SESSION_LOADER = """\
import json
import sys

def _load_script():
    script = json.loads(sys.stdin.readline())
    print("ready", flush=True)
    return compile(script, "<stdin>", "exec")

exec(_load_script())
"""
_SESSION_START_TIMEOUT = 30

_sessions: dict[str, dict] = {}
# Sessões cuja entrega falhou, já sem vaga nem container: a rodada seguinte
# recebe EXECUTION_ERROR em vez de SESSION_NOT_FOUND. Guarda o instante da falha.
_failed_sessions: dict[str, float] = {}
_DELIVERY_ERROR_DETAIL = "Falha ao entregar o código ao container."

_MAX_SESSIONS = int(os.environ.get("WANDA_MAX_SESSIONS", "4"))
_MAX_SESSION_AGE = int(os.environ.get("WANDA_MAX_SESSION_AGE", "300"))
_session_limit = asyncio.Semaphore(_MAX_SESSIONS)
# Uma criação atrasada ainda ocupa o Docker depois de a sessão devolver a vaga.
_container_creation_limit = asyncio.Semaphore(_MAX_SESSIONS)
_reaper_task: asyncio.Task | None = None

def _ensure_reaper_started() -> None:
    """Liga o faxineiro de sessões na primeira vez que for necessário (idempotente)."""
    global _reaper_task
    if _reaper_task is None:
        _reaper_task = asyncio.create_task(_reaper_loop())
        logger.info("Faxineiro de sessoes iniciado. limite=%s idade_max=%ss",
                    _MAX_SESSIONS, _MAX_SESSION_AGE)


async def _reaper_loop() -> None:
    """A cada 30s, mata sessões mais velhas que _MAX_SESSION_AGE (libera a vaga delas)."""
    while True:
        await asyncio.sleep(30)
        try:
            agora = time.monotonic()
            abandonadas = [
                sid for sid, s in list(_sessions.items())
                if agora - s.get("created_at", agora) > _MAX_SESSION_AGE
            ]
            for sid in abandonadas:
                logger.warning("Faxineiro matando sessao abandonada. session_id=%s", sid)
                await _kill_session(sid, wait_for_start=False)
            for sid, falhou_em in list(_failed_sessions.items()):
                if agora - falhou_em > _MAX_SESSION_AGE:
                    _failed_sessions.pop(sid, None)
        except Exception as e:
            logger.warning("Erro no faxineiro de sessoes. excecao=%s", type(e).__name__)

def _execute_in_container(script: str, timeout: int = 5) -> dict:
    container_name = f"wanda_runner_{uuid.uuid4().hex}"

    logger.info("Iniciando container. nome=%s", container_name)

    try:
        result = subprocess.run(
            [
                "docker", "run", "--rm",  # remove o container ao terminar
                "--interactive",  # mantém stdin aberto para receber o script
                "--network", "none",  # sem acesso à internet
                "--name", container_name,  # nome
                "--memory", "128m",  # limite de memória
                "--cpus", "0.5",  # limite de CPU
                "--user", "65534:65534",  # roda como usuario sem privilegios
                "--cap-drop", "ALL",  # remove capacidades extras do container
                "--security-opt", "no-new-privileges",  # impede escalacao de privilegios
                "--pids-limit", "64",  # limita quantidade de processos
                "--read-only",
                "python:3.11-alpine",  # imagem
                "python", "-",  # executa o script pela entrada padrão
            ],
            input=script,
            capture_output=True,  # captura stdout e stderr
            encoding="utf-8",
            timeout=timeout  # mata se demorar mais que timeout segundos
        )

        logger.info(
            "Container finalizado. nome=%s returncode=%s",
            container_name, result.returncode
        )

        # retorna resultado estruturado
        return {
            "ok": result.returncode == 0,
            "timed_out": False,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "returncode": result.returncode
        }

    except subprocess.TimeoutExpired:
        # timeout estourou
        # matar o container
        logger.error("Timeout. Matando container. nome=%s erro=TIMEOUT", container_name)
        subprocess.run(
            ["docker", "kill", container_name],
            capture_output=True,  # silencia o output
            text=True,
            check=False
        )
        return {
            "ok": False,
            "timed_out": True,
            "stdout": "",
            "stderr": "Tempo limite de execução atingido.",
            "returncode": -1
        }

    except Exception as e:
        # erro inesperado
        logger.error(
            "Erro inesperado ao executar container. nome=%s erro=EXECUTION_ERROR excecao=%s",
            container_name, type(e).__name__
        )
        return {
            "ok": False,
            "timed_out": False,
            "stdout": "",
            "stderr": str(e),
            "returncode": -1
        }

def _build_submit_script(code: str, test_cases: list) -> str:
    return f"""\
import sys

{code}

test_cases = {test_cases}

for i, args in enumerate(test_cases):
    try:
        result = strategy(*args)
    except Exception as e:
        print(f"Erro no caso {{i}}: {{e}}", file=sys.stderr)
        sys.exit(1)

sys.exit(0)
"""


def run_submit(code: str, test_cases: list, timeout: int = 30) -> dict:
    script = _build_submit_script(code, test_cases)
    return _execute_in_container(script, timeout)


def _build_run_script(code: str, test_cases: list, valid_returns: list) -> str:
    return f"""\
import sys
import json

{code}

test_cases = {test_cases}
valid_returns = {valid_returns}
results = []

for i, args in enumerate(test_cases):
    try:
        output = strategy(*args)
        game_valid = output in valid_returns
        entry = {{
            "output": output,
            "valid": True,
            "gameValid": game_valid
        }}
        if not game_valid:
            entry["fallback"] = "NEXT_AVAILABLE_CARD"
            entry["note"] = "Retorno fora do esperado. O jogo ignora esse valor e usa a próxima carta disponível na mão do jogador."
        results.append(entry)
    except Exception as e:
        results.append({{
            "output": None,
            "valid": False,
            "gameValid": False,
            "error": str(e)
        }})
        break

print(json.dumps(results))
sys.exit(0)
"""


def run_tests(code, test_cases, valid_returns, timeout=5):
    script = _build_run_script(code, test_cases, valid_returns)
    result = _execute_in_container(script, timeout)

    if not result["ok"]:
        return result

    import json
    last_line = result["stdout"].strip().split("\n")[-1]
    try:
        result["results"] = json.loads(last_line)
    except json.JSONDecodeError as e:
        logger.error(
            "Falha ao parsear JSON do container. erro=EXECUTION_ERROR excecao=%s",
            type(e).__name__
        )
        result["ok"] = False
        result["stderr"] = "Erro interno ao processar resultado."
        result["results"] = []

    return result




def _build_session_script(code_p1: str, code_p2: str) -> str:
    """
    Gera o script que roda dentro do container durante toda a partida.
    Fica em loop lendo um JSON por linha do stdin, executa as duas
    estratégias e escreve um JSON por linha no stdout.

    sys.stdout é redirecionado para /dev/null antes de carregar o código
    dos jogadores — qualquer print dentro das strategies é silenciado.
    O stdout real é preservado em _real_stdout e usado exclusivamente
    para o protocolo JSON de comunicação com o Java.
    """
    return f"""\
import json
import sys
import os

# preserva o stdout real — canal de comunicação com o Java
_real_stdout = sys.stdout

# redireciona sys.stdout para /dev/null — silencia prints dos jogadores
sys.stdout = open(os.devnull, "w")

# --- código do jogador 1 ---
{code_p1}
strategy_p1 = strategy

# --- código do jogador 2 ---
{code_p2}
strategy_p2 = strategy

# loop de partida: 1 linha de input = 1 round
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        params = json.loads(line)
        r1 = strategy_p1(*params["p1"])
        r2 = strategy_p2(*params["p2"])
        _real_stdout.write(json.dumps({{"p1": r1, "p2": r2}}) + "\\n")
        _real_stdout.flush()
    except Exception as e:
        _real_stdout.write(json.dumps({{"error": str(e)}}) + "\\n")
        _real_stdout.flush()
"""


async def create_session(code_p1: str, code_p2: str) -> str:
    _ensure_reaper_started()       # garante que o faxineiro está rodando
    await _session_limit.acquire()  # porteiro: pega uma vaga (ou espera na fila)
    try:
        session_id = uuid.uuid4().hex
        container_name = f"wanda_session_{session_id}"
        script = _build_session_script(code_p1, code_p2)

        logger.info("Criando sessao. session_id=%s", session_id)

        session = {
            "container_name": container_name,
            "created_at": time.monotonic(),
            "process": None,
        }
        session["delivery"] = asyncio.create_task(_start_session(session_id, session, script))
        _sessions[session_id] = session
        return session_id
    except Exception:
        _session_limit.release()
        raise


async def _create_session_container(container_name: str) -> None:
    try:
        creator = await asyncio.create_subprocess_exec(
            "docker", "create", "--rm", "--interactive", "--init",
            "--name", container_name,
            "--network", "none",
            "--memory", "128m",
            "--cpus", "0.5",
            "--user", "65534:65534",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--pids-limit", "64",
            "--read-only",
            "python:3.11-alpine",
            "python", "-u", "-c", _SESSION_LOADER,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        if await creator.wait() != 0:
            raise RuntimeError("Falha ao criar o container.")
    finally:
        _container_creation_limit.release()


async def _start_session(session_id: str, session: dict, script: str) -> bool:
    try:
        async with asyncio.timeout(_SESSION_START_TIMEOUT):
            await _container_creation_limit.acquire()
            if session_id not in _sessions:
                _container_creation_limit.release()
                return False
            creation = asyncio.create_task(_create_session_container(session["container_name"]))
            session["creation"] = creation
            # O Docker pode terminar a criação depois do prazo da preparação.
            await asyncio.shield(creation)
            if session_id not in _sessions:
                return False
            process = await asyncio.create_subprocess_exec(
                "docker", "start", "--attach", "--interactive", session["container_name"],
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            session["process"] = process
            process.stdin.write((json.dumps(script) + "\n").encode("utf-8"))
            await process.stdin.drain()
            # Só o carregador confirma o recebimento da linha completa.
            if await process.stdout.readline() != b"ready\n":
                raise RuntimeError("O carregador não confirmou o recebimento.")
        return True
    except Exception as e:
        logger.error(
            "Falha ao entregar script. session_id=%s erro=EXECUTION_ERROR excecao=%s",
            session_id, type(e).__name__
        )
        # se a sessão já foi encerrada, não há rodada para avisar
        if session_id in _sessions:
            _failed_sessions[session_id] = time.monotonic()
        await _kill_session(session_id, wait_for_start=False)
        return False


async def execute_round(session_id: str, params_p1: list, params_p2: list, timeout: int = 5) -> dict:
    session = _sessions.get(session_id)
    if session is None and _failed_sessions.pop(session_id, None) is not None:
        logger.error("Round em sessao com entrega falha. session_id=%s erro=EXECUTION_ERROR", session_id)
        return {
            "ok": False,
            "player1Choice": None,
            "player2Choice": None,
            "error": "EXECUTION_ERROR",
            "errorDetail": _DELIVERY_ERROR_DETAIL,
        }
    if session is None:
        logger.error("Sessao nao encontrada. session_id=%s erro=SESSION_NOT_FOUND", session_id)
        return {
            "ok": False,
            "player1Choice": None,
            "player2Choice": None,
            "error": "SESSION_NOT_FOUND",
            "errorDetail": f"Sessão '{session_id}' não existe ou já foi encerrada.",
        }

    # monta o payload do round
    payload = json.dumps({"p1": params_p1, "p2": params_p2}) + "\n"

    try:
        # A entrega continua em segundo plano se a chamada HTTP for cancelada.
        if not await asyncio.shield(session["delivery"]) or session_id not in _sessions:
            raise ConnectionError(_DELIVERY_ERROR_DETAIL)
        process = session["process"]
        async with asyncio.timeout(timeout):
            process.stdin.write(payload.encode("utf-8"))
            await process.stdin.drain()
            raw = await process.stdout.readline()
        response = json.loads(raw.decode().strip())

        # o script pode retornar {"error": "..."} em caso de exceção interna
        if "error" in response:
            logger.error(
                "Erro de execucao no container. session_id=%s erro=EXECUTION_ERROR",
                session_id
            )
            # sessão é encerrada: container em estado desconhecido após exceção
            await _kill_session(session_id)
            return {
                "ok": False,
                "player1Choice": None,
                "player2Choice": None,
                "error": "EXECUTION_ERROR",
                "errorDetail": response["error"],
            }

        logger.info("Round executado. session_id=%s", session_id)
        return {
            "ok": True,
            "player1Choice": response["p1"],
            "player2Choice": response["p2"],
            "error": None,
            "errorDetail": None,
        }

    except asyncio.TimeoutError:
        logger.error("Timeout no round. session_id=%s erro=TIMEOUT", session_id)
        # encerra a sessão — container travado não é aproveitável
        await _kill_session(session_id, wait_for_start=False)
        return {
            "ok": False,
            "player1Choice": None,
            "player2Choice": None,
            "error": "TIMEOUT",
            "errorDetail": "Tempo limite do round atingido.",
        }

    except Exception as e:
        logger.error(
            "Erro inesperado no round. session_id=%s erro=EXECUTION_ERROR excecao=%s",
            session_id, type(e).__name__
        )
        await _kill_session(session_id)
        return {
            "ok": False,
            "player1Choice": None,
            "player2Choice": None,
            "error": "EXECUTION_ERROR",
            "errorDetail": str(e),
        }


async def close_session(session_id: str) -> None:
    if session_id not in _sessions and session_id not in _failed_sessions:
        logger.warning(
            "Tentativa de fechar sessao inexistente. session_id=%s erro=SESSION_NOT_FOUND",
            session_id
        )
        return

    # não espera o Docker criar o container: a remoção segue em segundo plano
    await _kill_session(session_id, wait_for_start=False)
    logger.info("Sessao encerrada. session_id=%s", session_id)


async def _kill_session(session_id: str, *, wait_for_start: bool = True) -> None:
    session = _sessions.pop(session_id, None)
    if session is None:
        # a falha de entrega já devolveu a vaga: só esquece o registro dela
        _failed_sessions.pop(session_id, None)
        return

    # a sessão estava registrada => segurava uma vaga: devolve agora.
    # A liberação independe do resultado da remoção no Docker.
    _session_limit.release()

    delivery = session["delivery"]
    wait_for_delivery = delivery is not asyncio.current_task()
    removal = asyncio.create_task(_remove_session_container(session_id, session, wait_for_delivery))
    # Encerramento, timeout de rodada e faxineiro podem seguir enquanto o Docker cria.
    if wait_for_start or delivery.done():
        await asyncio.shield(removal)


async def _remove_session_container(session_id: str, session: dict, wait_for_delivery: bool) -> None:
    if wait_for_delivery:
        await session["delivery"]

    creation = session.get("creation")
    if creation is None:
        return
    # Remove por nome só depois de o Docker terminar a criação.
    await asyncio.gather(creation, return_exceptions=True)

    process = session["process"]
    container_name = session["container_name"]
    if process is not None:
        process.stdin.close()

    try:
        # Também remove um container criado que ainda não foi iniciado.
        remover = await asyncio.create_subprocess_exec(
            "docker", "rm", "--force", container_name,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await remover.wait()
    except Exception as e:
        logger.warning("Erro ao remover container. session_id=%s excecao=%s", session_id, type(e).__name__)
    finally:
        if process is not None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
