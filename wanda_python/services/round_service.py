from wanda_python.runner.container_runner import (create_session as runner_create_session,
    execute_round as runner_execute_round, close_session as runner_close_session)
import logging

logger = logging.getLogger(__name__)

class RoundService:

    async def create_session(self, code_p1: str, code_p2: str) -> str:
        logger.info('Criando sessao de partida')
        session_id = await runner_create_session(code_p1, code_p2)
        logger.info('Sessao criada. session_id=%s', session_id)
        return session_id

    async def execute_round(self, session_id: str, params_p1: list, params_p2: list, timeout: int = 5) -> dict:
        logger.info('Executando round. session_id=%s', session_id)
        result = await runner_execute_round(session_id, params_p1, params_p2, timeout)
        return result

    async def close_session(self, session_id: str) -> None:
        logger.info('Encerrando sessao. session_id=%s', session_id)
        await runner_close_session(session_id)