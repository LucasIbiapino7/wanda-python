from typing import Protocol, Dict, Any, Tuple
from .registry import REGISTRY, GameSpec
from .pipelines.jokenpo import JokenpoPipeline
from .pipelines.bits import BitsPipeline

class GameFeedbackPipeline(Protocol):
    def feedback(self, code: str, assistant_style: str, function_name: str, openai_api_key: str) -> dict:
        """
        Retorna dict padronizado:
        {
          "valid": bool,
          "answer": str,
          "thought": str
        }
        """
    def run(self, code: str, assistant_style: str, function_name: str, openai_api_key: str) -> Dict[str, Any]:
        """
        Execução de testes do jogo (assinatura + testes).
        Retorna:
        {
          "valid": bool,
          "answer": str,
          "thought": str
        }
        """
    def validate(self, code: str, assistant_style: str, function_name: str, openai_api_key: str) -> Dict[str, Any]:
        """
        Validação completa do jogo (assinatura + testes finais).
        Retorna:
        {
          "valid": bool,
          "answer": str,
          "thought": str
        }
        """

def resolve_pipeline(game_name: str, function_name: str) -> Tuple[GameSpec, GameFeedbackPipeline]:
    spec = REGISTRY.get(game_name)
    if not spec:
        raise ValueError("Jogo não suportado.")

    if function_name not in spec.functions:
        raise ValueError("Função inválida para o jogo.")

    # Fábricas para cada jogo
    if game_name == "JOKENPO":
        return spec, JokenpoPipeline(spec)
    elif game_name == "BITS":
        return spec, BitsPipeline(spec)

    raise ValueError("Pipeline não encontrado para o jogo.")
