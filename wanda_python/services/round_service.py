from wanda_python.runner.container_runner import (create_session as runner_create_session,
    execute_round as runner_execute_round, close_session as runner_close_session)

class RoundService:

    async def create_session(self, code_p1: str, code_p2: str) -> str:
        return await runner_create_session(code_p1, code_p2)

    async def execute_round(self, session_id: str, params_p1: list, params_p2: list, timeout: int = 5) -> dict:
        return await runner_execute_round(session_id, params_p1, params_p2, timeout)

    async def close_session(self, session_id: str) -> None:
        await runner_close_session(session_id)
