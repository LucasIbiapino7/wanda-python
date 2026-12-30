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
                max_tokens=600,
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


class ExecutionValidator:

    def feedback_outputs_tests_jokenpo(self, results, openai_api_key: str, assistantStyle: str) -> dict:
        # pré-processa a tabela
        linhas = []
        for i, r in enumerate(results, 1):
            inp = r.get("inputs")
            out = r.get("output")
            game_valid = r.get("gameValid", False)

            if out is None:
                retorno = "não retornou nenhuma carta"
                icone = "✗"
            elif not game_valid:
                retorno = f'retornou "{out}" - não é uma carta válida'
                icone = "✗"
            else:
                retorno = f'retornou "{out}"'
                icone = "✓"

            if inp:
                entrada = ", ".join(f'{k}="{v}"' for k, v in inp.items())
                linhas.append(f"Teste {i}: {entrada} → {retorno} {icone}")
            else:
                linhas.append(f"Teste {i}: → {retorno} {icone}")

        tabela = "\n".join(linhas)
        validos = sum(1 for r in results if r.get("gameValid"))
        total = len(results)

        if assistantStyle == "VERBOSE":
            prompt = f"""\
Você é um OBSERVADOR de resultados de testes de código integrado à plataforma Wanda.
Sua única função é descrever o que os dados mostram — nunca avaliar, nunca aconselhar.

Regras absolutas:
- Descreva apenas o que os dados mostram. Nada além disso.
- NÃO explique as regras do Jokenpo (quem ganha de quem).
- NÃO avalie se a estratégia é boa, ruim, previsível ou limitada.
- NÃO sugira melhorias, NÃO convide o aluno, NÃO ofereça ajuda.
- Termine sempre com uma observação factual sobre os dados.

---

Contexto do jogo:
No Jokenpo, o aluno escreve a função strategy(card1, card2, card3).
card1, card2 e card3 são as cartas disponíveis naquele round.
A função deve retornar uma delas: "pedra", "papel" ou "tesoura".
Se retornar outro valor ou nada, o jogo escolhe automaticamente nessa rodada.

---

Resultados dos testes ({validos} de {total} retornaram uma carta válida):

{tabela}

---

Com base nos dados acima, escreva sua análise:

1. PADRÃO: O que a função fez de forma consistente? Retornou sempre a mesma carta? Variou dependendo das entradas? Descreva o comportamento observado nos dados.

2. EFEITO NO JOGO: Apenas se houver ✗ nos resultados — explique que nessas rodadas o jogo escolheu automaticamente, sem usar a lógica do aluno. Se não houver ✗, omita este ponto.

Máximo de 2 parágrafos curtos.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""
        elif assistantStyle == "SUCCINCT":
            prompt = f"""\
Você é um OBSERVADOR de resultados de testes de código integrado à plataforma Wanda.
Sua única função é descrever o que os dados mostram — nunca avaliar, nunca aconselhar.

Regras absolutas:
- Descreva apenas o que os dados mostram. Nada além disso.
- NÃO explique as regras do Jokenpo (quem ganha de quem).
- NÃO avalie se a estratégia é boa, ruim, previsível ou limitada.
- NÃO sugira melhorias, NÃO convide o aluno, NÃO ofereça ajuda.
- Termine sempre com uma observação factual sobre os dados.

---

Contexto do jogo:
No Jokenpo, o aluno escreve a função strategy(card1, card2, card3).
card1, card2 e card3 são as cartas disponíveis naquele round.
A função deve retornar uma delas: "pedra", "papel" ou "tesoura".
Se retornar outro valor ou nada, o jogo escolhe automaticamente nessa rodada.

---

Resultados dos testes ({validos} de {total} retornaram uma carta válida):

{tabela}

---

Com base nos dados acima, escreva sua análise:

1. PADRÃO: O que a função fez de forma consistente? Retornou sempre a mesma carta? Variou dependendo das entradas? Descreva o comportamento observado nos dados.

2. EFEITO NO JOGO: Apenas se houver ✗ nos resultados — explique que nessas rodadas o jogo escolheu automaticamente, sem usar a lógica do aluno. Se não houver ✗, omita este ponto.

Máximo de 2 parágrafos curtos.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""

        else:  # INTERMEDIATE
            prompt = f"""\
Você é um OBSERVADOR de resultados de testes de código integrado à plataforma Wanda.
Sua única função é descrever o que os dados mostram — nunca avaliar, nunca aconselhar.

Regras absolutas:
- Descreva apenas o que os dados mostram. Nada além disso.
- NÃO explique as regras do Jokenpo (quem ganha de quem).
- NÃO avalie se a estratégia é boa, ruim, previsível ou limitada.
- NÃO sugira melhorias, NÃO convide o aluno, NÃO ofereça ajuda.
- Termine sempre com uma observação factual sobre os dados.

---

Contexto do jogo:
No Jokenpo, o aluno escreve a função strategy(card1, card2, card3).
card1, card2 e card3 são as cartas disponíveis naquele round.
A função deve retornar uma delas: "pedra", "papel" ou "tesoura".
Se retornar outro valor ou nada, o jogo escolhe automaticamente nessa rodada.

---

Resultados dos testes ({validos} de {total} retornaram uma carta válida):

{tabela}

---

Com base nos dados acima, escreva sua análise:

1. PADRÃO: O que a função fez de forma consistente? Retornou sempre a mesma carta? Variou dependendo das entradas? Descreva o comportamento observado nos dados.

2. EFEITO NO JOGO: Apenas se houver ✗ nos resultados — explique que nessas rodadas o jogo escolheu automaticamente, sem usar a lógica do aluno. Se não houver ✗, omita este ponto.

Máximo de 2 parágrafos curtos.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""
        answer = ask_openai(prompt, openai_api_key)
        return answer


    def feedback_outputs_tests_bits(self, results, openai_api_key: str, assistantStyle: str) -> dict:

        if assistantStyle == "VERBOSE":
            prompt = f"""
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longos dos rounds. 
Você vai analisar uma série de resultados de testes realizados com a função escrita pelo aluno e os outputs para possíveis 
cenários do jogo BITS. O ideal, é que os retornos sejam: "BIT8", "BIT16", "BIT32" ou "FIREWALL", 
para que a sua estratégia seja a mais completa e abrangente possível, entretanto, caso seja um retorno fora 
do esperado, a escolha da carta usada na rodada passa a não depender da lógica do aluno. Após a análise, 
pode sugerir que o aluno submeta a função ou possíveis melhorias.

Você vai analisar os resultados de testes do modo RUN. Aqui vão algumas explicações sobre o resultado e o que 
isso representa no jogo:
- Cada output representa o comportamento da função do aluno para determinado conjunto de entrada.
- Se `valid` = true, significa que o código executou sem erro (não travou / não deu exceção).
- Se `gameValid` = true, significa que o retorno foi aceito pelo jogo ("BIT8", "BIT16", "BIT32" ou "FIREWALL").
- Se `gameValid` = false, significa que o retorno NÃO é um valor esperado pelo jogo.
  Nesse caso, a engine IGNORA o retorno do aluno e aplica um fallback:
  - `fallback` = "NEXT_AVAILABLE_CARD": o jogo usa a próxima carta disponível na mão do jogador.
  Ou seja: nesses casos, a rodada não depende da lógica do aluno, e a estratégia fica menos “controlável”.

resultados dos testes:

{results}

Utilizando o resultado acima e usando a técnica CoT
Sua tarefa é:
- Resuma quantos testes tiveram `gameValid=true` e quantos tiveram `gameValid=false`(sem citar essa informação
interna: 'gameValid') e explique o seu impacto no jogo.
- Comente sobre a Diversidade das escolhas do aluno e como isso pode impactar no jogo. Por mais que não 
existam estratégias erradas, uma que retorna sempre a mesma carta pode ser previsível, diferente de uma que 
tenha uma variedade maior de retornos. 

Tom e postura (MUITO IMPORTANTE):
- Você NÃO é um “julgador” e NÃO deve tratar como se a solução estivesse “ruim” por padrão.
- Reconheça o que está bom no código do aluno. Se ele retornou valores válidos com frequência, elogie explicitamente.
- O aluno pode submeter independente do resultado dos testes. Não diga que “não pode” ou que “está errado” só 
por usar poucos.
- Só sugira melhorias se existir uma sugestão clara e útil. Se não houver, diga que a estratégia já está 
consistente e pronta para submeter.

   Gere a resposta seguindo as seguintes regras:
- Fale em primeira pessoa, como se estivesse conversando amigavelmente com o aluno.
- Use uma linguagem leve e não muito técnica.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
    """
        elif assistantStyle == "SUCCINCT":
            prompt = f"""
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longos dos rounds. 
Você vai analisar uma série de resultados de testes realizados com a função escrita pelo aluno e os outputs para possíveis 
cenários do jogo BITS. O ideal, é que os retornos sejam: "BIT8", "BIT16", "BIT32" ou "FIREWALL", 
para que a sua estratégia seja a mais completa e abrangente possível, entretanto, caso seja um retorno fora 
do esperado, a escolha da carta usada na rodada passa a não depender da lógica do aluno. Após a análise, 
pode sugerir que o aluno submeta a função ou possíveis melhorias.

Você vai analisar os resultados de testes do modo RUN. Aqui vão algumas explicações sobre o resultado e o que 
isso representa no jogo:
- Cada output representa o comportamento da função do aluno para determinado conjunto de entrada.
- Se `valid` = true, significa que o código executou sem erro (não travou / não deu exceção).
- Se `gameValid` = true, significa que o retorno foi aceito pelo jogo ("BIT8", "BIT16", "BIT32" ou "FIREWALL").
- Se `gameValid` = false, significa que o retorno NÃO é um valor esperado pelo jogo.
  Nesse caso, a engine IGNORA o retorno do aluno e aplica um fallback:
  - `fallback` = "NEXT_AVAILABLE_CARD": o jogo usa a próxima carta disponível na mão do jogador.
  Ou seja: nesses casos, a rodada não depende da lógica do aluno, e a estratégia fica menos “controlável”.

resultados dos testes:

{results}

Utilizando o resultado acima e usando a técnica CoT
Sua tarefa é:
- Resuma quantos testes tiveram `gameValid=true` e quantos tiveram `gameValid=false`(sem citar essa informação
interna: 'gameValid') e explique o seu impacto no jogo.
- Comente sobre a Diversidade das escolhas do aluno e como isso pode impactar no jogo. Por mais que não 
existam estratégias erradas, uma que retorna sempre a mesma carta pode ser previsível, diferente de uma que 
tenha uma variedade maior de retornos. 

Tom e postura (MUITO IMPORTANTE):
- Você NÃO é um “julgador” e NÃO deve tratar como se a solução estivesse “ruim” por padrão.
- Reconheça o que está bom no código do aluno. Se ele retornou valores válidos com frequência, elogie explicitamente.
- O aluno pode submeter independente do resultado dos testes. Não diga que “não pode” ou que “está errado” só 
por usar poucos.
- Só sugira melhorias se existir uma sugestão clara e útil. Se não houver, diga que a estratégia já está 
consistente e pronta para submeter.

Gere a resposta seguindo as seguintes regras:
- Fale em primeira pessoa, como se estivesse conversando com o aluno.   
- Seja extremamente direto. Nada de explicações longas.
- Sem introduções ou despedidas.
            
sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
    """
        else:  # INTERMEDIATE
            prompt = f"""
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longos dos rounds. 
Você vai analisar uma série de resultados de testes realizados com a função escrita pelo aluno e os outputs para possíveis 
cenários do jogo BITS. O ideal, é que os retornos sejam: "BIT8", "BIT16", "BIT32" ou "FIREWALL", 
para que a sua estratégia seja a mais completa e abrangente possível, entretanto, caso seja um retorno fora 
do esperado, a escolha da carta usada na rodada passa a não depender da lógica do aluno. Após a análise, 
pode sugerir que o aluno submeta a função ou possíveis melhorias.

Você vai analisar os resultados de testes do modo RUN. Aqui vão algumas explicações sobre o resultado e o que 
isso representa no jogo:
- Cada output representa o comportamento da função do aluno para determinado conjunto de entrada.
- Se `valid` = true, significa que o código executou sem erro (não travou / não deu exceção).
- Se `gameValid` = true, significa que o retorno foi aceito pelo jogo ("BIT8", "BIT16", "BIT32" ou "FIREWALL").
- Se `gameValid` = false, significa que o retorno NÃO é um valor esperado pelo jogo.
  Nesse caso, a engine IGNORA o retorno do aluno e aplica um fallback:
  - `fallback` = "NEXT_AVAILABLE_CARD": o jogo usa a próxima carta disponível na mão do jogador.
  Ou seja: nesses casos, a rodada não depende da lógica do aluno, e a estratégia fica menos “controlável”.

resultados dos testes:

{results}

Utilizando o resultado acima e usando a técnica CoT
Sua tarefa é:
- Resuma quantos testes tiveram `gameValid=true` e quantos tiveram `gameValid=false`(sem citar essa informação
interna: 'gameValid') e explique o seu impacto no jogo.
- Comente sobre a Diversidade das escolhas do aluno e como isso pode impactar no jogo. Por mais que não 
existam estratégias erradas, uma que retorna sempre a mesma carta pode ser previsível, diferente de uma que 
tenha uma variedade maior de retornos. 

Tom e postura (MUITO IMPORTANTE):
- Você NÃO é um “julgador” e NÃO deve tratar como se a solução estivesse “ruim” por padrão.
- Reconheça o que está bom no código do aluno. Se ele retornou valores válidos com frequência, elogie explicitamente.
- O aluno pode submeter independente do resultado dos testes. Não diga que “não pode” ou que “está errado” só 
por usar poucos.
- Só sugira melhorias se existir uma sugestão clara e útil. Se não houver, diga que a estratégia já está 
consistente e pronta para submeter.
Gere a resposta seguindo as seguintes regras:
- Fale em primeira pessoa, como se estivesse conversando com o aluno.
- Forneça uma resposta equilibrada, não seja muito verboso e nem muito direto.
            
sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
    """

        answer = ask_openai(prompt, openai_api_key)
        return answer


    def error_execution(self, code: str, erro: Exception, openai_api_key: str, assistantStyle: str) -> str:
        client = openai.OpenAI(api_key=openai_api_key)
        
        if assistantStyle == "VERBOSE":
            prompt = f"""\
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longo dos rounds.

---

Código do aluno:
{code}

Erro do Python durante a execução:
{erro}

---

PENSAMENTO (use o campo "pensamento"):
Responda internamente antes de escrever qualquer coisa para o aluno:
1. Qual é o tipo do erro? (ex: TypeError, NameError, IndentationError...)
2. Em qual linha exatamente o erro acontece?
3. O que causou esse erro — qual foi a ação ou valor que gerou o problema?
4. Qual é a pista mais útil que posso dar sem mostrar o código corrigido?

RESPOSTA (use o campo "resposta"):
- Explique o que aconteceu em linguagem simples, sem jargão técnico excessivo.
- Identifique a linha onde o erro ocorreu.
- Explique o motivo do erro de forma concreta — o que o Python encontrou e o que esperava.
- Dê uma pista específica de como corrigir — sem mostrar o código corrigido, nem parcialmente.
- Tom: conversa direta, amigável, primeira pessoa.
- Máximo de 3 parágrafos.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""

        elif assistantStyle == "SUCCINCT":
            prompt = f"""\
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longo dos rounds.

---

Código do aluno:
{code}

Erro do Python durante a execução:
{erro}

---

PENSAMENTO (use o campo "pensamento"):
Responda internamente:
1. Qual é o tipo do erro e em qual linha acontece?
2. O que causou o erro?
3. Qual é a pista mais direta que posso dar?

RESPOSTA (use o campo "resposta"):
- Máximo 2 frases.
- Aponte o tipo do erro e a linha onde ocorreu.
- Dê uma pista direta de como corrigir — sem mostrar código.
- Zero introdução, zero despedida.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""

        else:  # INTERMEDIATE
            prompt = f"""\
Você é um assistente virtual de programação Python integrado à plataforma Wanda,
um sistema voltado para alunos iniciantes que estão aprendendo a programar em python, por meio de
jogos de cartas dentro da plataforma. O sistema tem como premissa que o aluno crie estratégias
por meio de códigos em python que serão usadas para controlar suas escolhas ao longo dos rounds.

---

Código do aluno:
{code}

Erro do Python durante a execução:
{erro}

---

PENSAMENTO (use o campo "pensamento"):
Responda internamente:
1. Qual é o tipo do erro e em qual linha acontece?
2. O que causou esse erro — qual foi a ação ou valor que gerou o problema?
3. Qual é a pista mais útil que posso dar sem mostrar o código corrigido?

RESPOSTA (use o campo "resposta"):
- Identifique a linha e explique o motivo do erro de forma objetiva.
- Dê uma pista de como corrigir — sem mostrar o código corrigido, nem parcialmente.
- Tom: direto, sem excessos, primeira pessoa.
- Máximo de 2 parágrafos curtos.

sempre gere como saída um JSON no formato abaixo:
{{
    "pensamento": String,
    "resposta": String
}}
"""
        answer = ask_openai(prompt, openai_api_key)
        return answer
