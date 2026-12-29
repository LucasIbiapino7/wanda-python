# 03: Logs sem dados do aluno

Status: feito
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

Os logs do serviço levam só identificadores e o tipo do erro. A saída do código do aluno, o erro gerado por ele e as cartas que a função devolveu deixam de ser registrados. As respostas da API não mudam.

## Pronto quando

- [x] Um marcador colocado no `print()`, na mensagem de erro e no retorno de uma função não aparece nos logs do serviço, em dica, testar, enviar e sessão
- [x] Erros inesperados registram o nome da classe da exceção, não o texto dela
- [x] Os logs continuam trazendo `session_id`, nome do container, `game`, `function`, código de retorno e tipo do erro (`TIMEOUT`, `EXECUTION_ERROR`, `SESSION_NOT_FOUND`)
- [x] O campo `errorDetail` da resposta continua igual
- [x] Depois do rebuild, o script do ticket 01 não acusa diferença
- [x] Níveis de log e formato não mudaram (ficam para o O-05)

## Comentários

Após o rebuild no Docker, os 62 cenários do ticket 01 passaram sem diferenças. A conferência por HTTP cobriu dica, testar, enviar e sessão com marcadores de saída, erro e retorno ausentes dos logs. A sessão preservou o conteúdo de `errorDetail`. Uma falha na inicialização registrou `JSONDecodeError`. Nenhum container de sessão ficou aberto.
