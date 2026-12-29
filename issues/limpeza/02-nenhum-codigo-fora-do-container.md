# 02: Nenhum código de aluno roda fora do container

Status: feito
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

O código de aluno passa a ser executado só no container isolado. As rotas antigas de round, todos os `exec()` e o código que ficou sem uso deixam de existir. Dica, testar, enviar e sessão continuam iguais.

## Pronto quando

- [x] `POST /api/round`, `POST /api/round/bits` e `GET /api/validate` não existem mais. As duas de round respondem 404; `GET /api/validate` responde 405, porque `POST /api/validate` (enviar) usa o mesmo caminho e continua
- [x] Uma busca não encontra `exec()` nem `eval()` executando código de aluno no serviço
- [x] Saíram os DTOs de round, os métodos órfãos do validador de execução, os blocos comentados e os validadores e imports sem uso do serviço de validação, e o método repetido da pipeline do BITS
- [x] Cada remoção foi confirmada por busca antes. O que as pipelines usam continua, inclusive a explicação de erro e os feedbacks sobre resultados de teste
- [x] O `AGENTS.md` não cita mais execução legada, e mantém a proibição de executar código de aluno fora do container
- [x] Depois do rebuild, o script do ticket 01 não acusa diferença
- [x] Prompts, modelo da IA e proteções do container não mudaram
