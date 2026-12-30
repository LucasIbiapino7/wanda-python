# AGENTS.md — wanda-python

Motor do Wanda: valida código Python de alunos, executa em containers Docker e gera dicas com a OpenAI. O único cliente é a API Java.

## Regras invioláveis
- Código de aluno só é executado via `wanda_python/runner/container_runner.py`, em container isolado. Fora dele, é proibido executar código de aluno, inclusive com `exec()` ou `eval()`. Análise estática com `ast.parse()` ou `compile()` é permitida.
- Código de aluno nunca é gravado em disco nem em volume: entra no container pela entrada padrão.
- No duelo, cada jogador roda no próprio container, que recebe só o código e os parâmetros dele. Nada do adversário entra ali.
- As proteções do container (sem rede, somente leitura, sem privilégios, limites de memória, CPU, processos e tempo) nunca são afrouxadas para fazer algo funcionar.
- A dica nunca entrega a função pronta; no máximo, mostra o trecho do passo atual.
- Logs levam só identificadores (`session_id`, `game`, `function`, nome do container). Nunca registre nome, e-mail, código do aluno, a saída dele (stdout/stderr) nem mensagem de erro gerada pelo código dele.
- O `.env` não é aberto nem exibido. As variáveis estão no `.env.example`.

## Git
- Ao começar um item, se a branch atual for a `v2`, crie a branch dele a partir dela antes de gravar qualquer arquivo, com tipo e nome curto (ex.: `feature/duelos-em-fila`, `fix/expirar-desafio`, `refactor/limpeza`), e diga ao usuário o nome escolhido. Commits do item vão nessa branch.
- Mensagem de commit: `tipo: o que mudou`, em português, numa linha curta. Tipos: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.
- O commit leva só a mensagem: sem `Co-Authored-By`, link de sessão ou menção a IA.
- Sem merge e sem PR. Push só quando pedido. Nunca trabalhe na `main` (push nela faz deploy em produção) nem na `develop`.
- `git add` com caminhos explícitos, nunca `-A` ou `.`: há artefatos que não devem entrar em commit.

## Agent skills
- **Issues:** markdown local em `issues/<nome-do-item>/`, versionado. Antes de começar um ticket, leia `docs/agents/issue-tracker.md` (formato e atualização do `Status:`).
- **Rótulos de triagem:** os cinco padrão, numa linha `Triagem:` do ticket. Veja `docs/agents/triage-labels.md`.
- **Docs de domínio:** um contexto só (`GLOSSARY.md` e `docs/adr/` na raiz). Veja `docs/agents/domain.md`.

## Contrato com a API Java
- São contrato: rotas, nomes de campo dos DTOs em `wanda_python/schema/`, códigos de erro (`SESSION_NOT_FOUND`, `TIMEOUT`, `EXECUTION_ERROR`), o formato `valid`/`answer`/`thought` e os nomes de jogo e função em `games/registry.py`. Mudanças só aditivas (campo novo opcional).
- Quebre o contrato só quando a spec ou o ticket pedir explicitamente. Nesse caso, liste ao final o que precisa mudar no Java.

## Rodar e testar
- Só via Docker: `docker compose up --build -d`. O código é copiado para a imagem, então toda mudança exige rebuild antes de testar. O compose usa a rede externa `wanda-network` (`docker network create wanda-network` se ela não existir).
- O `requirements.txt` é a fonte de verdade das dependências: dependência nova entra nele e pede rebuild.
- Teste novo: pytest em `tests/`, versionado. Se o pytest ainda não estiver configurado, avise em vez de configurar por conta própria.
- Os scripts `test_*.py` da raiz são legado. Servem para conferir (`docker exec wanda-python python test_container.py` imprime resultados para leitura humana), mas não crie novos.

## Partes frágeis
- O estado das sessões (`_sessions`, o semáforo de `WANDA_MAX_SESSIONS` e o faxineiro) vive na memória do processo. O serviço roda com um único worker uvicorn; nada pode presumir múltiplos workers ou réplicas.
- Os prompts estão inline nos validators, duplicados por estilo (`VERBOSE`/`SUCCINCT`). Uma mudança de prompt vale para os dois estilos e é conferida com um código de aluno real, verificando na mão que a resposta não entrega a função. O modelo (`gpt-4o-mini`) e o JSON `pensamento`/`resposta` só mudam se for pedido.

## Convenções
- Log: `logger.info("Mensagem sem acento. chave=%s", valor)`, com `%s`, nunca f-string.
