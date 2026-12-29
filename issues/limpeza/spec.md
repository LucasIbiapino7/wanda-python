# Limpeza: código morto e perigoso (wanda-python)

A parte do Java está em `issues/limpeza/spec.md` do repositório `wanda-java`. As duas podem ser feitas em qualquer ordem: nenhum caminho vivo do Java chama as rotas removidas aqui.

## Problem Statement

O motor ainda tem rotas antigas (`/round` e `/round/bits`) que executam código de aluno com `exec()` dentro do próprio serviço, fora do container isolado. Elas não pedem senha, a porta do serviço é publicada pelo compose e o serviço tem acesso ao Docker da máquina. Quem alcançar essa porta pode controlar o Docker do servidor.

Além disso, há outros `exec()` que ninguém chama mais, código sem uso que confunde quem lê, e logs que registram a saída e os erros do código do aluno, o que o `AGENTS.md` proíbe.

## Solution

O código de aluno passa a ser executado somente no container isolado. As rotas antigas, os `exec()` e o código sem uso deixam de existir. Os logs levam só identificadores e o tipo do erro. Pedir dica, testar, enviar e duelar continuam funcionando como hoje.

## User Stories

1. Como responsável pelo Wanda, quero que nenhum código de aluno rode fora do container, para que um código malicioso não alcance o servidor.
2. Como responsável pelo Wanda, quero que `/round` e `/round/bits` não existam mais, para que não haja execução sem isolamento exposta na rede.
3. Como aluno, quero pedir uma dica e recebê-la como hoje, para continuar aprendendo sem interrupção.
4. Como aluno, quero testar minha função nos dois jogos e ver o resultado como hoje, para saber se ela funciona.
5. Como aluno, quero enviar minha função e tê-la aceita ou recusada pelos mesmos critérios de hoje, para poder duelar.
6. Como aluno, quero ser avisado de laço infinito como hoje, para corrigir minha função.
7. Como aluno, quero que um erro na minha função continue sendo explicado, para entender o que corrigir.
8. Como aluno, quero que meus duelos e torneios continuem rodando, para competir com meus colegas.
9. Como aluno, quero que meu código, a saída dele e os erros dele não apareçam em logs, para que só eu e meu professor os vejamos.
10. Como desenvolvedor, quero achar nos logs a sessão, o jogo, a função e o tipo do erro, para investigar uma falha sem ver dados do aluno.
11. Como desenvolvedor, quero que só exista código em uso, para entender o motor sem seguir caminhos mortos.
12. Como desenvolvedor, quero uma única fonte de dependências, para não instalar pelo caminho errado.
13. Como desenvolvedor, quero que arquivos compilados não estejam no git, para que os diffs mostrem só mudanças reais.
14. Como agente de código, quero que o `AGENTS.md` descreva o repositório como ele está, para não seguir regras sobre código que já saiu.

## Implementation Decisions

**Rotas removidas**
- `POST /api/round`, `POST /api/round/bits` e `GET /api/validate`. É uma quebra de contrato deliberada: nem o Java nem o front as usam.
- Continuam iguais: `POST /api/feedback`, `POST /api/run`, `POST /api/validate`, `POST /api/session`, `POST /api/session/execute` e `DELETE /api/session/{id}`. Atenção: `GET /api/validate` sai, `POST /api/validate` (enviar) fica.

**Código removido**
- No serviço de rounds: a execução direta das funções dos jogadores. Ficam só criar, executar e encerrar sessão.
- Os DTOs das rotas de round.
- No validador de execução: todos os métodos com `exec()` e os auxiliares que só eles chamam. Ficam a explicação de erro de execução e os dois feedbacks sobre resultados de teste (Jokenpô e BITS), que as pipelines usam.
- No serviço de validação: os blocos comentados, os validadores instanciados e não usados e os imports sem uso.
- Na pipeline do BITS: a definição repetida do método que monta a árvore sintática.
- Um método só sai depois de uma busca confirmar que nada o chama.

**Logs**
- Saem dos logs: o `stdout` do container, o detalhe do erro gerado pelo código do aluno e as cartas devolvidas pelas funções (são a saída delas).
- Em erros inesperados, o log leva o nome da classe da exceção, não o texto dela.
- Ficam `session_id`, nome do container, `game`, `function`, código de retorno e tipo do erro (`TIMEOUT`, `EXECUTION_ERROR`, `SESSION_NOT_FOUND`).
- Só o log muda: o campo `errorDetail` da resposta continua igual.

**Repositório**
- Saem do git os arquivos `.pyc`, o `pyproject.toml` e o `poetry.lock`. O `requirements.txt` não muda.
- Sai do README o que trata de Poetry e de rodar manualmente.
- No `AGENTS.md`, saem as menções a código legado que deixou de existir. A proibição de executar código de aluno fora do container fica.
- Os scripts `test_*.py` locais, fora do git, não são tocados.

**Limites**
- As proteções do container, os prompts, o modelo da IA e as mensagens ao aluno não mudam.
- Limpeza não se mistura com refatoração do que está vivo.

## Testing Decisions

- **Sem testes automatizados novos.** Eles são o próximo item do backlog (M-02), por decisão do usuário.
- **Um único ponto de verificação: a API HTTP do serviço**, rodando em Docker. Um bom teste aqui olha só o que o Java enxerga, que é a resposta.
- **Antes e depois:** as mesmas chamadas são feitas na versão atual e na versão limpa, e os resultados são comparados. A versão atual precisa ser registrada antes da primeira mudança.
- **Casos de dica, testar e enviar**, para `jokenpo1`, `jokenpo2` e `bits`: função correta, erro de execução, laço infinito, erro de sintaxe, assinatura errada e import proibido.
- **Casos de sessão**, com funções dos dois jogos: rodada normal, erro de execução, tempo esgotado, sessão inexistente e encerramento.
- **O que se compara:** o status HTTP, `valid`, os códigos de erro e as mensagens fixas. O texto escrito pela IA varia a cada chamada e não é comparado; basta não vir vazio.
- **Depois da mudança:** `/api/round` e `/api/round/bits` respondem 404; uma busca não encontra `exec()` nem `eval()` executando código de aluno; e um marcador colocado no `print()`, no erro e no retorno de uma função não aparece nos logs do serviço.
- **Recursos:** não sobra container de sessão aberto no fim.
- **Referência existente:** o script `test_container.py` e os scripts HTTP de sessão da raiz.
- **Conferência final do usuário:** testar, enviar e duelar na tela, com Java e Python rodando.

## Out of Scope

- Testes automatizados e a configuração do pytest (M-02).
- Níveis de log, campos fixos e erros registrados em duplicidade (O-05).
- Unificar a chamada à OpenAI, hoje repetida em três validadores (M-06).
- A configuração de telemetria, mesmo desligada (O-01).
- Senha entre Java e Python, limite de saída, rota `/health` e cada jogador no seu processo (M-04).
- Hotfix na `main`: o Wanda está fora do ar, e a limpeza vai para produção com o resto da `v2`.

## Further Notes

- O Docker precisa estar ligado antes de qualquer mudança, para registrar o comportamento atual.
- As chamadas de dica e de teste usam a chave da OpenAI e têm um custo pequeno.
- Para o M-02: o `.gitignore` ignora `test_*.py` em qualquer pasta, então os testes novos em `tests/` não entrariam no git sem ajustar essa regra.
