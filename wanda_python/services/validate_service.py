from wanda_python.schema.validate_dto import ValidateRequest, ValidateResponse
from dotenv import load_dotenv
from wanda_python.validators.syntax_validator import SyntaxValidator
from wanda_python.validators.malicious_checker import MaliciousChecker
from ..games.registry import REGISTRY
from ..games.router import resolve_pipeline
import asyncio
import ast
import logging
import os

logger = logging.getLogger(__name__)


def _log_context(data: ValidateRequest) -> str:
    spec = REGISTRY.get(data.gameName)
    if spec is None:
        return ""
    if data.functionName in spec.functions:
        return " game=%s function=%s" % (spec.name, data.functionName)
    return " game=%s" % spec.name


def _complete(
    operation: str, context: str, response: ValidateResponse, *, error_type: str = "",
) -> ValidateResponse:
    failure = " error_type=%s" % error_type if error_type else ""
    logger.info("%s concluido.%s valid=%s%s", operation, context, response.valid, failure)
    return response


class ValidateService:

    def __init__(self):
        load_dotenv()
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.syntax_validator = SyntaxValidator()
        self.malicious_checker = MaliciousChecker()

    async def validate(self, data: ValidateRequest) -> ValidateResponse:
        operation = "Envio"
        context = _log_context(data)
        logger.debug("Enviando codigo.%s", context)
        code = data.code  # Pega a função
        # 1 Validação: Sintaxe e indentação
        response_validate = await asyncio.to_thread(self.syntax_validator.validate, code, data.assistantStyle, self.openai_api_key)
        if response_validate:
            thought = response_validate["pensamento"]
            answer = response_validate["resposta"]
            return _complete(operation, context, ValidateResponse.create(False, answer, thought),
                             error_type="SyntaxError")
        tree = ast.parse(code)  # Vai ser usada nas próximas duas validações (árvore do código)
        # 2 Validação: Verificando comandos maliciosos
        malicious_errors = self.malicious_checker.validate(tree)
        if malicious_errors:
            return _complete(operation, context, ValidateResponse.create(False, malicious_errors, ""),
                             error_type="MALICIOUS_CODE")
        # 3 Validação: Assinatura e execução de testes via pipeline
        _, pipeline = resolve_pipeline(data.gameName, data.functionName)
        result = await asyncio.to_thread(
            pipeline.validate,
            code=code,
            assistant_style=data.assistantStyle,
            function_name=data.functionName,
            openai_api_key=self.openai_api_key
        )
        
        if not result.get("valid", False):
            response = ValidateResponse.create(False, str(result.get("answer", "")), str(result.get("thought", "")))
        else:
            response = ValidateResponse.create(True, "aceita", "")
        return _complete(operation, context, response)

    async def feedback(self, data: ValidateRequest) -> ValidateResponse:
        operation = "Pedido de dica"
        context = _log_context(data)
        logger.debug("Preparando dica.%s", context)
        code = data.code # Pega a função
        # 1 Validação: Sintaxe e indentação
        response_validate = await asyncio.to_thread(self.syntax_validator.validate, code, data.assistantStyle, self.openai_api_key)
        if response_validate:
            thought = response_validate["pensamento"]
            answer = response_validate["resposta"]
            return _complete(operation, context, ValidateResponse.create(False, answer, thought),
                             error_type="SyntaxError")
        
        tree = ast.parse(code)
        # 2 Validação: Verificando comandos maliciosos
        malicious_errors = self.malicious_checker.validate(tree)
        if malicious_errors:
            return _complete(operation, context, ValidateResponse.create(False, malicious_errors, ""),
                             error_type="MALICIOUS_CODE")

        # 3 Validação: Assinatura e semântica via pipeline
        _, pipeline = resolve_pipeline(data.gameName, data.functionName)
        out = await asyncio.to_thread(
            pipeline.feedback,
            code=data.code,
            assistant_style=data.assistantStyle,
            function_name=data.functionName,
            openai_api_key=self.openai_api_key
        )
        # result: {"valid": bool, "answer": str, "thought": str}

        response = ValidateResponse.create(valid=bool(out.get("valid", False)), answer=str(out.get("answer", "")),
            thought=str(out.get("thought", ""))
        )
        return _complete(operation, context, response)

    async def run(self, data: ValidateRequest) -> ValidateResponse:
        operation = "Teste"
        context = _log_context(data)
        logger.debug("Iniciando teste.%s", context)
        code = data.code

        # 1) Sintaxe
        response_validate = await asyncio.to_thread(self.syntax_validator.validate, code, data.assistantStyle, self.openai_api_key)
        if response_validate:
            response = ValidateResponse.create(
                valid=False,
                answer=response_validate.get("resposta", ""),
                thought=response_validate.get("pensamento", "")
            )
            return _complete(operation, context, response, error_type="SyntaxError")

        # 2) AST para malicioso
        try:
            tree = ast.parse(code)
        except SyntaxError:
            response = ValidateResponse.create(False, "Erro de sintaxe ao analisar o código.", "")
            return _complete(operation, context, response, error_type="SyntaxError")

        # 3) Malicioso
        malicious_errors = self.malicious_checker.validate(tree)
        if malicious_errors:
            return _complete(operation, context, ValidateResponse.create(False, malicious_errors, ""),
                             error_type="MALICIOUS_CODE")

        # 4) Pipeline -> RUN
        _, pipeline = resolve_pipeline(data.gameName, data.functionName)
        out = await asyncio.to_thread(
            pipeline.run,
            code=data.code,
            assistant_style=data.assistantStyle,
            function_name=data.functionName,
            openai_api_key=self.openai_api_key
        )

        response = ValidateResponse.create(
            valid=bool(out.get("valid", False)),
            answer=str(out.get("answer", "")),
            thought=str(out.get("thought", ""))
        )
        return _complete(operation, context, response)
