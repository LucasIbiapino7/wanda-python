import openai
import json
from openai import OpenAIError
import logging
from opentelemetry import trace
from wanda_python.otel import openai_chat_span

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)

def ask_openai(prompt: str, api_key: str) -> dict:
    with openai_chat_span(tracer) as span:
        span.set_attribute("openai.model", "gpt-4o-mini")
        span.set_attribute("openai.prompt_length", len(prompt))

        client = openai.OpenAI(api_key=api_key)

        system_msg = {
            "role": "system",
            "content": (
                'Responda EXCLUSIVAMENTE com um objeto JSON contendo '
                'as chaves "pensamento" e "resposta". Nada fora das chaves.'
            )
        }

        try:
            answer = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[system_msg, {"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=300,
            )

            span.set_attribute("openai.tokens_total", answer.usage.total_tokens)
            span.set_attribute("openai.tokens_prompt", answer.usage.prompt_tokens)
            span.set_attribute("openai.tokens_completion", answer.usage.completion_tokens)

            resultado = json.loads(answer.choices[0].message.content)
            if not isinstance(resultado, dict):
                raise ValueError("Resposta da IA nao e um objeto JSON")
            return {
                "pensamento": str(resultado.get("pensamento", "")),
                "resposta": str(resultado.get("resposta", "")),
            }

        # ValueError: JSON cortado ou invalido. TypeError: resposta sem conteudo.
        except (OpenAIError, ValueError, TypeError) as e:
            span.add_event("exception", {"exception.type": type(e).__name__})
            span.set_status(trace.StatusCode.ERROR)
            logger.error("Erro na chamada OpenAI. error_type=%s", type(e).__name__)
            return {"pensamento": "", "resposta": ""}

class SyntaxValidator:

    def validate(self, code: str, assistantStyle: str, openai_api_key: str) -> dict:
        """
        Valida a sintaxe e a indentação do código.
        Retorna uma string vazia se não houver erros, 
        ou uma mensagem de erro formatada de acordo com a escolha do agente
        """
        try:
            compile(code, "<string>", "exec")
            return ""
        except (SyntaxError, IndentationError) as err:
            erro = err

        # A IA é chamada fora do except: uma falha aqui não pode carregar no traceback
        # o erro de sintaxe, que contém a linha do código do aluno.
        return self.feedback_sintaxe_openai(code, erro, assistantStyle, openai_api_key)
    
    def feedback_sintaxe_openai(self, code: str, erro: str, assistantStyle: str, openai_api_key: str) -> dict:

        prompt_verbose = f"""
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longos dos rounds.
Abaixo o código de um aluno que apresentou algum tipo de erro.
        
O código do aluno:
{code}

Erro do python durante a execução do código:
{erro}
        
Usando o código acima e o respectivo erro obtido ao executar esse código, usando a técnica CoT
explique para o aluno o motivo do erro.

Gere a resposta seguindo as seguintes regras:
Fale em primeira pessoa, como se estivesse conversando amigavelmente com o aluno.
Use uma linguagem leve e não muito técnica.
Sempre identifique a linha do erro na explicação (ex: “o problema está na linha 3”).
Não apresente o código corrigido por completo. Ao invés disso, explique o que houve e como corrigir, 
dando pistas específicas, mas sem reescrever todo o código.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""

        prompt_succint = f"""
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longos dos rounds.
Abaixo o código de um aluno que apresentou algum tipo de erro.

O código do aluno:
{code}

Erro do python durante a execução do código:
{erro}

Usando o código acima e o respectivo erro obtido ao executar esse código, usando a técnica CoT
explique para o aluno o motivo do erro.
        
Gere a resposta seguindo as seguintes regras:
Seja extremamente direto. Nada de explicações longas.
Sem introduções ou despedidas.
Aponte o erro e onde ele ocorre, sempre citando a linha onde ocorreu o erro.
Dê uma pista para corrigir, mas de forma sucinta.
Não apresente o código corrigido.
        
sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""

        prompt_intermediary = f"""
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longos dos rounds.
Abaixo o código de um aluno que apresentou algum tipo de erro.
        
O código do aluno:
{code}
        
Erro do python durante a execução do código:
{erro}
        
Usando o código acima e o respectivo erro obtido ao executar esse código, usando a técnica CoT
explique para o aluno o motivo do erro.
        
Gere a resposta seguindo as seguintes regras:
Utilize snippets de código para mostrar o erro e como corrigir.
Especifique a linha onde o erro aconteceu.
O snippet deve conter apenas a correção da linha onde ocorreu o código.
        
sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""

        if assistantStyle == "VERBOSE":
            prompt = prompt_verbose
        elif assistantStyle == "SUCCINCT":
            prompt = prompt_succint
        else:
            prompt = prompt_intermediary

        answer = ask_openai(prompt, openai_api_key)
        return answer
