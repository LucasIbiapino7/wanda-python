import subprocess
import uuid
import os
import json
import asyncio
import logging
import re
import time
from dataclasses import dataclass
from contextvars import Context
from wanda_python.games.registry import REGISTRY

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
_CHOICES_BY_ARITY: dict[int, set[str]] = {}
for game in REGISTRY.values():
    for function, parameters in game.signature.items():
        _CHOICES_BY_ARITY.setdefault(len(parameters), set()).update(game.valid_returns[function])
_KNOWN_CHOICES = set().union(*_CHOICES_BY_ARITY.values())

_MAX_SESSIONS = int(os.environ.get("WANDA_MAX_SESSIONS", "4"))
_MAX_SESSION_AGE = int(os.environ.get("WANDA_MAX_SESSION_AGE", "300"))
_session_limit = asyncio.Semaphore(_MAX_SESSIONS)
# Uma criação atrasada ainda ocupa o Docker depois de a sessão devolver a vaga.
_container_creation_limit = asyncio.Semaphore(_MAX_SESSIONS * 2)
_reaper_task: asyncio.Task | None = None


@dataclass
class _PlayerContainer:
    name: str
    startup: asyncio.Task | None = None
    creation: asyncio.Task | None = None
    process: asyncio.subprocess.Process | None = None


class _StudentExecutionError(RuntimeError):
    pass


class UnreadableTestResult(RuntimeError):
    pass


def _ensure_reaper_started() -> None:
    """Liga o faxineiro de sessões na primeira vez que for necessário (idempotente)."""
    global _reaper_task
    if _reaper_task is None:
        _reaper_task = asyncio.create_task(_reaper_loop(), context=Context())


async def _reaper_loop() -> None:
    """A cada 30s, mata sessões mais velhas que _MAX_SESSION_AGE (libera a vaga delas)."""
    logger.debug("Faxineiro de sessoes iniciado. limit=%s max_age_seconds=%s",
                _MAX_SESSIONS, _MAX_SESSION_AGE)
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
            logger.warning("Erro no faxineiro de sessoes. error_type=%s", type(e).__name__)

def _execute_in_container(script: str, timeout: int = 5) -> dict:
    container_name = f"wanda_runner_{uuid.uuid4().hex}"

    logger.debug("Iniciando container. container=%s", container_name)

    try:
        result = subprocess.run(
            [
                "docker", "run", "--rm",  # remove o container ao terminar
                "--interactive",  # mantém stdin aberto para receber o script
                "--log-driver", "none",  # stdout/stderr só pelo canal anexado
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

        daemon_start_error = (
            result.returncode in {126, 127}
            and result.stderr.startswith("docker: Error response from daemon:")
        )
        if result.returncode == 125 or daemon_start_error:
            logger.error("Falha ao iniciar container. container=%s error_type=EXECUTION_ERROR", container_name)
        elif result.returncode != 0:
            logger.info("Codigo falhou no container. container=%s error_type=EXECUTION_ERROR", container_name)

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
        logger.info("Tempo limite no container. container=%s error_type=TIMEOUT", container_name)
        try:
            removal = subprocess.run(["docker", "kill", container_name], capture_output=True)
            if removal.returncode and b"No such container:" not in removal.stderr:
                logger.warning("Falha ao encerrar container. container=%s error_type=EXECUTION_ERROR", container_name)
        except OSError as e:
            logger.warning("Falha ao encerrar container. container=%s error_type=%s", container_name, type(e).__name__)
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
            "Erro inesperado ao executar container. container=%s error_type=%s",
            container_name, type(e).__name__
        )
        return {
            "ok": False,
            "timed_out": False,
            "stdout": "",
            "stderr": str(e),
            "returncode": -1
        }
    finally:
        logger.debug("Container finalizado. container=%s", container_name)

def _build_submit_script(code: str, test_cases: list, valid_returns: list[str] | None, marker: str) -> str:
    diagnostics = f"_wanda_{marker}"
    record = f"{diagnostics}_record"
    report = f"{diagnostics}_report"
    return f"""\
import sys

def {diagnostics}():
    from builtins import Exception, any, issubclass, str, type
    stderr = sys.stderr
    valid_returns = {valid_returns!r}
    invalid_return = False

    def record(result):
        nonlocal invalid_return
        if valid_returns is not None and (
            not issubclass(type(result), str)
            or not any(str.__eq__(result, card) is True for card in valid_returns)
        ):
            invalid_return = True

    def report():
        if invalid_return:
            try:
                stderr.write("\\n" + {marker!r} + "\\n")
            except Exception:
                pass  # O aviso não invalida o envio.

    return record, report

{record}, {report} = {diagnostics}()
del {diagnostics}

{code}

test_cases = {test_cases}

for i, args in enumerate(test_cases):
    try:
        result = strategy(*args)
    except Exception as e:
        print(f"Erro no caso {{i}}: {{e}}", file=sys.stderr)
        sys.exit(1)
    {record}(result)

{report}()
sys.exit(0)
"""


def run_submit(
    code: str, test_cases: list, timeout: int = 30, *, valid_returns: list[str] | None = None,
) -> dict:
    marker = uuid.uuid4().hex
    script = _build_submit_script(code, test_cases, valid_returns, marker)
    result = _execute_in_container(script, timeout)
    if result["ok"] and result["stderr"].split("\n")[-1] == marker:
        logger.info("Codigo retornou valor invalido no envio. error_type=EXECUTION_ERROR")
        result["stderr"] = result["stderr"].removesuffix(marker).rstrip()
    return result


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

    last_line = result["stdout"].strip().split("\n")[-1]
    try:
        result["results"] = json.loads(last_line)
    except json.JSONDecodeError:
        logger.warning("Resultado ilegivel do container de teste. error_type=JSONDecodeError")
        result["ok"] = False
        result["stderr"] = "Erro interno ao processar resultado."
        result["results"] = []
    else:
        results = result["results"]
        if not isinstance(results, list) or any(
            not isinstance(entry, dict) or "valid" not in entry for entry in results
        ):
            logger.warning("Resultado ilegivel do container de teste. error_type=UnreadableTestResult")
        elif any(not entry["valid"] for entry in results):
            logger.info("Codigo falhou no teste. error_type=EXECUTION_ERROR")
        elif any(not entry.get("gameValid") for entry in results):
            logger.info("Codigo retornou valor invalido no teste. error_type=EXECUTION_ERROR")

    return result


def first_test_error(results) -> dict | None:
    try:
        return next((entry for entry in results if not entry["valid"]), None)
    except (TypeError, KeyError):
        # O runner já registrou o resultado fora do formato esperado.
        raise UnreadableTestResult from None




def _build_session_script(code: str) -> str:
    """
    Gera o script de um jogador para todas as rodadas da sessão.
    Cada linha do stdin contém os parâmetros da strategy do jogador.

    sys.stdout é redirecionado para /dev/null antes de carregar o código
    do jogador — qualquer print dentro da strategy é silenciado.
    O stdout real é preservado em _real_stdout e usado exclusivamente
    para o protocolo JSON de comunicação com o Java.
    """
    return f"""\
import json
import sys
import os
from types import ModuleType

# preserva o stdout real — canal de comunicação com o Java
_real_stdout = sys.stdout

# redireciona sys.stdout para /dev/null — silencia prints do jogador
sys.stdout = open(os.devnull, "w")

# Mantém os nomes do jogador separados dos nomes do protocolo.
student = ModuleType("__main__")
# O aluno usa estes módulos sem importar, como o duelo sempre permitiu.
student.__dict__.update(json=json, sys=sys, os=os)
sys.modules["__main__"] = student
exec(compile({code!r}, "<stdin>", "exec"), student.__dict__)

# loop de partida: 1 linha de input = 1 round
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        params = json.loads(line)
        if "strategy" not in student.__dict__:
            raise NameError("name 'strategy' is not defined")
        choice = student.__dict__["strategy"](*params)
        _real_stdout.write(json.dumps({{"choice": choice}}) + "\\n")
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
        players = tuple(
            _PlayerContainer(f"wanda_session_{session_id}_{position}")
            for position in (1, 2)
        )
        scripts = (_build_session_script(code_p1), _build_session_script(code_p2))

        session = {
            "players": players,
            "created_at": time.monotonic(),
            "round_lock": asyncio.Lock(),
        }
        session["delivery"] = asyncio.create_task(_start_session(session_id, players, scripts))
        _sessions[session_id] = session
        logger.info("Sessao criada. session_id=%s", session_id)
        return session_id
    except Exception:
        _session_limit.release()
        raise


async def _create_session_container(container_name: str) -> None:
    try:
        creator = await asyncio.create_subprocess_exec(
            "docker", "create", "--rm", "--interactive", "--init",
            "--name", container_name,
            "--log-driver", "none",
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


async def _start_player(session_id: str, player: _PlayerContainer, script: str) -> None:
    await _container_creation_limit.acquire()
    if session_id not in _sessions:
        _container_creation_limit.release()
        return
    player.creation = asyncio.create_task(_create_session_container(player.name))
    # O Docker pode terminar a criação depois do prazo da preparação.
    await asyncio.shield(player.creation)
    if session_id not in _sessions:
        return
    process = await asyncio.create_subprocess_exec(
        "docker", "start", "--attach", "--interactive", player.name,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    player.process = process
    process.stdin.write((json.dumps(script) + "\n").encode("utf-8"))
    await process.stdin.drain()
    # Só o carregador confirma o recebimento da linha completa.
    if await process.stdout.readline() != b"ready\n":
        raise RuntimeError("O carregador não confirmou o recebimento.")
    logger.debug("Container do duelo iniciado. container=%s", player.name)


async def _start_session(
    session_id: str, players: tuple[_PlayerContainer, _PlayerContainer], scripts: tuple[str, str],
) -> bool:
    if session_id not in _sessions:
        return False
    try:
        async with asyncio.timeout(_SESSION_START_TIMEOUT), asyncio.TaskGroup() as delivery:
            for player, script in zip(players, scripts, strict=True):
                player.startup = delivery.create_task(_start_player(session_id, player, script))
        return session_id in _sessions
    except Exception:
        logger.error(
            "Falha ao preparar containers do duelo. session_id=%s error_type=EXECUTION_ERROR",
            session_id,
        )
        # se a sessão já foi encerrada, não há rodada para avisar
        if session_id in _sessions:
            _failed_sessions[session_id] = time.monotonic()
        await _kill_session(session_id, wait_for_start=False)
        return False


async def _play_player(player: _PlayerContainer, params: list):
    process = player.process
    if process is None:
        raise ConnectionError(_DELIVERY_ERROR_DETAIL)
    process.stdin.write((json.dumps(params) + "\n").encode("utf-8"))
    await process.stdin.drain()
    try:
        raw = await process.stdout.readline()
        if not raw:
            raise ConnectionError("Container encerrou sem responder à rodada.")
        response = json.loads(raw)
        if "error" in response:
            raise _StudentExecutionError(response["error"])
        return response["choice"]
    except (ValueError, TypeError, KeyError) as e:
        raise _StudentExecutionError(str(e)) from e


async def _play_round(
    players: tuple[_PlayerContainer, _PlayerContainer], params: tuple[list, list], timeout: int,
) -> list:
    tasks = [
        asyncio.create_task(_play_player(player, values))
        for player, values in zip(players, params, strict=True)
    ]
    try:
        _, pending = await asyncio.wait(tasks, timeout=timeout)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
    return [
        TimeoutError() if task in pending else result
        for task, result in zip(tasks, results, strict=True)
    ]


async def execute_round(session_id: str, params_p1: list, params_p2: list, timeout: int = 5) -> dict:
    session = _sessions.get(session_id)
    if session is None and _failed_sessions.pop(session_id, None) is not None:
        return _round_error("EXECUTION_ERROR", _DELIVERY_ERROR_DETAIL)
    if session is None:
        return _session_not_found(session_id)

    async with session["round_lock"]:
        if session_id not in _sessions:
            if _failed_sessions.pop(session_id, None) is not None:
                return _round_error("EXECUTION_ERROR", _DELIVERY_ERROR_DETAIL)
            return _session_not_found(session_id)
        return await _execute_session_round(session_id, session, (params_p1, params_p2), timeout)


async def _execute_session_round(
    session_id: str, session: dict, params: tuple[list, list], timeout: int,
) -> dict:
    # A entrega continua em segundo plano se a chamada HTTP for cancelada.
    if not await asyncio.shield(session["delivery"]) or session_id not in _sessions:
        _failed_sessions.pop(session_id, None)
        return _round_error("EXECUTION_ERROR", _DELIVERY_ERROR_DETAIL)
    try:
        choices = await _play_round(session["players"], params, timeout)
    except asyncio.CancelledError:
        # Uma rodada interrompida pode ter deixado respostas nos canais.
        await _kill_session(session_id, wait_for_start=False)
        raise

    # A ordem dos resultados resolve a precedência quando ambos falham.
    for player, choice in zip(session["players"], choices, strict=True):
        if not isinstance(choice, BaseException):
            if player.process is not None and player.process.returncode is None:
                continue
            choice = ConnectionError("Container encerrou durante a rodada.")
        if isinstance(choice, TimeoutError):
            logger.info("Tempo limite na rodada. session_id=%s container=%s error_type=TIMEOUT",
                        session_id, player.name)
            await _kill_session(session_id, wait_for_start=False)
            return _round_error("TIMEOUT", "Tempo limite do round atingido.")
        if isinstance(choice, ConnectionError):
            logger.warning("Container caiu durante a rodada. session_id=%s container=%s error_type=EXECUTION_ERROR",
                           session_id, player.name)
        elif isinstance(choice, _StudentExecutionError):
            logger.info("Codigo falhou na rodada. session_id=%s container=%s error_type=EXECUTION_ERROR",
                        session_id, player.name)
        else:
            logger.error("Falha ao executar rodada. session_id=%s container=%s error_type=%s",
                         session_id, player.name, type(choice).__name__)
        await _kill_session(session_id)
        return _round_error("EXECUTION_ERROR", str(choice))

    # As funções dos jogos usam quantidades diferentes de parâmetros.
    if any(
        not isinstance(choice, str) or choice not in _CHOICES_BY_ARITY.get(len(values), _KNOWN_CHOICES)
        for choice, values in zip(choices, params, strict=True)
    ):
        logger.info("Codigo retornou valor invalido na rodada. session_id=%s error_type=EXECUTION_ERROR",
                    session_id)
    logger.debug("Rodada executada. session_id=%s", session_id)
    return {
        "ok": True,
        "player1Choice": choices[0],
        "player2Choice": choices[1],
        "error": None,
        "errorDetail": None,
    }


def _round_error(error: str, detail: str) -> dict:
    return {
        "ok": False,
        "player1Choice": None,
        "player2Choice": None,
        "error": error,
        "errorDetail": detail,
    }


def _session_not_found(session_id: str) -> dict:
    if re.fullmatch(r"[0-9a-f]{32}", session_id):
        logger.error("Sessao nao encontrada. session_id=%s error_type=SESSION_NOT_FOUND", session_id)
    else:
        logger.error("Sessao nao encontrada. error_type=SESSION_NOT_FOUND")
    return _round_error("SESSION_NOT_FOUND", f"Sessão '{session_id}' não existe ou já foi encerrada.")


async def close_session(session_id: str) -> None:
    if session_id not in _sessions and session_id not in _failed_sessions:
        if re.fullmatch(r"[0-9a-f]{32}", session_id):
            logger.debug("Sessao ja encerrada. session_id=%s", session_id)
        else:
            logger.debug("Sessao ja encerrada.")
        return

    # Não espera o Docker criar os containers: a remoção segue em segundo plano.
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
    removal = asyncio.create_task(_remove_session_containers(session_id, session, wait_for_delivery))
    # Encerramento, timeout de rodada e faxineiro podem seguir enquanto o Docker cria.
    if wait_for_start or delivery.done():
        await asyncio.shield(removal)


async def _remove_session_containers(session_id: str, session: dict, wait_for_delivery: bool) -> None:
    players = session["players"]
    if wait_for_delivery:
        for player in players:
            if player.startup is not None:
                player.startup.cancel()
        await session["delivery"]
    await asyncio.gather(*(_remove_player_container(session_id, player) for player in players))


async def _remove_player_container(session_id: str, player: _PlayerContainer) -> None:
    if player.creation is None:
        return
    # Remove por nome só depois de o Docker terminar a criação.
    await asyncio.gather(player.creation, return_exceptions=True)

    process = player.process
    if process is not None:
        process.stdin.close()

    try:
        # Também remove um container criado que ainda não foi iniciado.
        remover = await asyncio.create_subprocess_exec(
            "docker", "rm", "--force", player.name,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await remover.communicate()
        # Com --rm, o Docker também pode já estar removendo o container.
        already_removed = b"No such container:" in stderr
        removal_in_progress = b"removal of container " in stderr and b" is already in progress" in stderr
        if remover.returncode and not (already_removed or removal_in_progress):
            logger.warning("Falha ao remover container. session_id=%s container=%s error_type=EXECUTION_ERROR",
                           session_id, player.name)
    except Exception as e:
        logger.warning("Erro ao remover container. session_id=%s container=%s error_type=%s",
                       session_id, player.name, type(e).__name__)
    finally:
        if process is not None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
        logger.debug("Container do duelo finalizado. container=%s", player.name)
