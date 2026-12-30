# Padrão de logs (wanda-python)

Item O-05 do backlog. A parte do Java está em `issues/padrao-logs/spec.md` do repositório `wanda-java`. **Esta vem primeiro:** o Java só pode baixar as falhas de duelo para `INFO` quando a causa já sair daqui no nível certo. O contrato com a API Java não muda. Os termos seguem o `GLOSSARY.md`.

## Problem Statement

Os logs não ajudam a separar o que é problema do Wanda do que é um aluno aprendendo, e é difícil seguir uma falha de um serviço ao outro. Conferido em 30/12/2026:

- Tempo esgotado e exceção no código do aluno saem como `ERROR`, iguais a um container que não subiu.
- Depois de um tempo esgotado, a sessão já foi encerrada, e o pedido de encerramento do Java gera um `WARNING` falso.
- Cada rodada gera duas linhas `INFO`. Um duelo de Jokenpô tem pelo menos 42 rodadas: 84 linhas.
- Uma função que não existe no jogo gera um registro no roteador de jogos e outro no uvicorn.
- O Java envia o `trace_id`, mas com a telemetria desligada, que é o padrão, ele fica zerado aqui.
- As mensagens do uvicorn têm outro formato e não passam pela configuração de log do serviço.
- Com a telemetria ligada, uma exceção não tratada grava a própria mensagem no trace.
- A variável que liga a telemetria não está no compose nem no `.env.example`.

## Solution

O serviço segue o mesmo padrão de logs do Java. Todo `ERROR` é um problema do Wanda, cada erro aparece uma vez, os campos têm sempre o mesmo nome, e nada do aluno além de ids aparece em logs ou traces. O `trace_id` liga cada linha daqui ao pedido no Java.

## User Stories

**Desenvolvedor**

1. Como desenvolvedor, quero que `ERROR` signifique sempre uma falha do Wanda, para saber o que precisa de atenção.
2. Como desenvolvedor, quero que a falha do código do aluno seja `INFO`, para ela não se misturar aos problemas do serviço.
3. Como desenvolvedor, quero ver em `ERROR` um container que não subiu ou uma sessão que sumiu, para investigar o motor.
4. Como desenvolvedor, quero ver em `WARN` um container que caiu no meio da rodada, porque a causa pode ser do aluno ou do Docker.
5. Como desenvolvedor, quero que cada erro apareça uma vez, para não contar o mesmo problema duas vezes.
6. Como desenvolvedor, quero buscar pelo `trace_id` e achar as linhas do Java e do Python do mesmo pedido, mesmo com a telemetria desligada.
7. Como desenvolvedor, quero que o faxineiro de sessões não carregue o `trace_id` de um pedido que não tem relação com ele, para a busca não enganar.
8. Como desenvolvedor, quero saber o tipo e o lugar de um erro inesperado, para corrigi-lo sem precisar da mensagem original.
9. Como desenvolvedor, quero os mesmos nomes de campo nos dois serviços, para usar uma busca só.
10. Como desenvolvedor, quero que as mensagens do uvicorn tenham o mesmo formato, para ler e filtrar tudo do mesmo jeito.
11. Como desenvolvedor, quero ligar o `DEBUG` por configuração e ver cada rodada, para investigar um duelo.
12. Como desenvolvedor, quero ligar a telemetria por uma variável documentada, para não depender de ler o código.
13. Como desenvolvedor do Java, quero que rotas, campos, status e códigos de erro continuem iguais, para não mudar nada por causa deste item.

**Aluno**

14. Como aluno, quero que meu código, a saída dele e os erros dele não apareçam em logs nem em traces, para que só eu e meu professor os vejamos.
15. Como aluno, quero testar, enviar, pedir dica e duelar como hoje.

**Responsável pelo Wanda**

16. Como responsável pelo Wanda, quero que nenhuma biblioteca leve dados do aluno aos logs, mesmo com o `DEBUG` ligado.
17. Como responsável pelo Wanda, quero que a telemetria continue desligada por padrão, para não arriscar os containers dos duelos.

**Agente de código**

18. Como agente de código, quero o padrão escrito no repositório, para seguir as mesmas regras em código novo.

## Implementation Decisions

**Padrão escrito**
- Nasce o `docs/logs.md`, com o texto abaixo, idêntico ao do `wanda-java`.
- No `AGENTS.md`, a linha de convenção sobre log dá lugar a um ponteiro para ele. Mantém-se o uso de `%s`, nunca f-string. A regra inviolável sobre logs passa a citar também os traces.

```markdown
# Padrão de logs

Este arquivo tem uma cópia igual no wanda-java e no wanda-python. Os dois mudam juntos.

## Formato
Mensagem em português, sem acento, e campos `chave=valor` separados por espaço, sem vírgula:
`Torneio finalizado. tournament_id=12 winner_id=7`

Em produção, cada linha é um JSON com `timestamp`, `level`, `logger`, `message`, `service`,
`trace_id`, `span_id`, `user_id` (só no Java) e `stack_trace` (só em erro inesperado).

## Níveis
- ERROR: o Wanda falhou e alguém da equipe precisa olhar.
- WARN: algo anormal que o Wanda contornou, ou acesso negado (403).
- INFO: fato concluído do produto, pedido recusado (4xx) ou falha do código do aluno.
- DEBUG: passo intermediário. Desligado em produção.

## Erros
- Cada serviço registra um erro uma vez, onde ele é tratado. Quem relança não registra.
- Uma falha que passa pelos dois serviços tem um registro em cada, com o mesmo `trace_id`.
- Erro inesperado leva `error_type` e stack trace (arquivo, linha e função), nunca a mensagem
  da exceção.

## Campos
Campo novo só entra depois de acrescentado aqui, nas duas cópias.
- Automáticos: `service`, `trace_id`, `span_id`, `user_id` (só no Java: quem fez o pedido).
- Domínio: `target_user_id` (usuário afetado, quando não é quem fez o pedido), `student_id`,
  `classroom_id`, `challenge_id`, `tournament_id`, `match_id`, `player1_id`, `player2_id`,
  `winner_id`, `session_id`, `container`, `game`, `function`.
- Falha: `error_type`, `route`, `status`, `attempts`.
- Contagens e estados simples são permitidos, em inglês (`participants`, `valid`).

## Nunca, em logs nem em traces
Nome, e-mail, código de aluno, saída ou erro dele, mensagem de exceção, texto livre (como nome
de torneio) e URL recebida. Use o padrão da rota: `/match/{id}`.
`game` e `function` só entram depois de validados.
```

**Configuração de log**
- Uma configuração só. Hoje há duas, e a segunda não tem efeito, porque a primeira já instalou a saída.
- Texto no desenvolvimento e JSON em produção, pela variável de formato que já existe. O texto também mostra `trace_id` e `span_id`.
- Os níveis saem com os mesmos nomes do Java: `WARN`, não `WARNING`.
- As mensagens do uvicorn passam por essa configuração. O log de acesso dele é desligado.
- As proteções atuais continuam: `openai`, `httpx` e `httpcore` nunca abaixo de `INFO`, e `SyntaxWarning` ignorado.

**`trace_id` e telemetria**
- O `trace_id` recebido do Java aparece nos logs com a telemetria ligada ou desligada. Desligada, o serviço mantém um provedor de traces local, sem exportador e sem conexão gRPC. Conferido em 30/12/2026: assim o id chega ao log.
- `OTEL_ENABLED` entra no compose como `${OTEL_ENABLED:-false}` e no `.env.example`. Um valor já definido no servidor continua valendo.
- O faxineiro nasce dentro do primeiro pedido e herdaria o `trace_id` dele para sempre. Ele passa a rodar fora do contexto de qualquer pedido.

**Níveis**

| Situação | Nível |
|---|---|
| Tempo esgotado, exceção ou resposta inválida do código do aluno, em teste, envio ou duelo | `INFO` |
| Validação, dica ou teste concluído, com `valid` | `INFO` |
| Código recusado pelo filtro de código malicioso | `INFO` |
| Sessão criada e sessão encerrada | `INFO`, uma linha cada |
| Container do duelo que caiu no meio da rodada | `WARN` |
| Sessão abandonada encerrada pelo faxineiro, erro no faxineiro ou ao remover container | `WARN` |
| Resultado ilegível do container de teste | `WARN` |
| Container que não subiu ou não recebeu o script, inclusive o `docker run` com código 125 | `ERROR` |
| Rodada pedida para uma sessão que não existe | `ERROR` |
| Falha na chamada à OpenAI, porque o aluno fica sem a dica | `ERROR` |
| Início de validação, dica ou teste; início e fim de container; cada rodada | `DEBUG` |
| Encerrar uma sessão já encerrada | `DEBUG` |

**Cada erro uma vez**
- O roteador de jogos deixa de registrar antes de relançar.
- A falha de entrega do script é registrada quando acontece. A rodada que a encontra depois não a registra de novo.
- Um tratador único registra o erro não previsto, com `error_type`, `route`, `status` e stack trace. O uvicorn não pode registrar a mesma exceção em seguida: o Starlette a relança mesmo quando há um tratador para `Exception`.
- Pedido recusado por formato (422) gera uma linha `INFO`, com `route`, `status` e `error_type`, sem o corpo, que contém o código do aluno.
- Status e corpo das respostas não mudam em nenhum desses casos.

**Erro inesperado sem a mensagem**
- O stack trace leva arquivo, linha e função, também das exceções encadeadas. Não leva a mensagem nem o texto da linha: em um erro de sintaxe, esse texto é o código do aluno.
- A proteção fica na configuração de log, para valer também para bibliotecas e para o que é enviado ao Loki.

**Traces**
- As falhas da OpenAI gravam no trace só o tipo.
- A exceção que a instrumentação do FastAPI grava sozinha perde a mensagem, tanto no evento quanto na descrição do status. Conferido em 30/12/2026: hoje ela aparece nos dois.

**Campos**
- `nome` vira `container`, e `erro` e `excecao` viram `error_type`. Falha de duelo usa o código do contrato (`TIMEOUT`, `EXECUTION_ERROR`, `SESSION_NOT_FOUND`), e erro inesperado usa a classe da exceção.
- `function` só é registrada se existir no jogo. O valor chega como texto livre.

**O que o Java envia e recebe**
- Java → Python: o cabeçalho `traceparent: 00-<trace_id>-<span_id>-<flags>`, como hoje.
- Python → Java: nada muda.

## Testing Decisions

- **Um ponto de teste só: a API HTTP em Docker**, chamada como o Java chama, olhando a resposta e o que sai no log do container. Nada testa funções internas.
- **Sem pytest neste item.** Ele chega no M-02, que transforma esta conferência em teste.
- **Script de conferência** em `issues/padrao-logs/`, com funções sintéticas, a partir das conferências de `issues/limpeza/` e `issues/isolar-adversarios/`. O nome não pode começar com `test_`, que o `.gitignore` ignora.
- **Antes e depois:** o script roda antes da primeira mudança e precisa acusar os problemas. Depois, não acusa nenhum.
- Os casos que não dependem um do outro rodam ao mesmo tempo, dentro do limite de vagas, para a conferência terminar em cerca de um minuto.

**Casos**
- Marcadores no código, no `print()`, na mensagem de erro, no retorno e no nome da função não aparecem em nenhuma linha, em dica, testar, enviar e duelo, inclusive com `DEBUG`.
- Cada falha gera uma linha, no nível da tabela: tempo esgotado, exceção do aluno, container derrubado de propósito, sessão inexistente, função que não existe no jogo e pedido malformado.
- Encerrar a sessão depois de um tempo esgotado não gera `WARN`.
- Um duelo com várias rodadas não gera linha por rodada em `INFO`, e gera em `DEBUG`.
- Com a telemetria desligada, um `traceparent` enviado aparece como `trace_id` nas linhas daquele pedido. O faxineiro não o carrega.
- Em JSON, toda linha é um JSON válido com as chaves do padrão, inclusive as do uvicorn.
- Os traces são conferidos com um exportador em memória, em um processo à parte, sem coletor: a mensagem da exceção não aparece.

**O resto não mudou:** as conferências da limpeza, do isolamento entre alunos e do isolamento dos adversários rodam de novo, sem diferença nas respostas.

**Conferência final do usuário:** depois da parte do Java, com os dois rodando, testar, enviar e duelar na tela e buscar um `trace_id` nos dois logs.

## Out of Scope

- Ligar a telemetria em produção. Um comentário no código diz que ela já corrompeu containers de partida quando não havia coletor. Precisa de um teste próprio; o I-05 (Ambiente local) é um bom momento. Enquanto estiver desligada, os logs daqui só aparecem no `docker logs`.
- Métricas (O-02) e alertas (I-04).
- Pytest (M-02).
- Mudar o status da resposta para uma função que não existe no jogo. Ela continua respondendo 500 e, por isso, é `ERROR` nos dois serviços.
- Tirar o `.env` da imagem: o `.dockerignore` não o exclui. Recomendado como item próprio.

## Further Notes

- **Limite aceito:** sem a mensagem da exceção, alguns erros vão exigir reproduzir o caso para entender o detalhe.
- **Limite aceito:** um código de aluno que termine com o código 125 é registrado como container que não subiu.
- Quem filtra logs por `erro=`, `excecao=` ou `nome=` precisa passar aos nomes novos. Nada no `wanda-infra` depende deles.
