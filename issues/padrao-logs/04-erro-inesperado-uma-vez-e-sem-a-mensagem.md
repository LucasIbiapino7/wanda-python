# 04: Erro inesperado uma vez e sem a mensagem

Status: a fazer
Bloqueado por: 02

Spec: `spec.md` nesta pasta.

## O que fazer

Um erro não previsto gera uma linha `ERROR`, com o tipo e o lugar em que aconteceu, sem a mensagem da exceção. O mesmo vale para os traces. Um pedido recusado por formato gera uma linha `INFO`, sem o corpo. Status e corpo das respostas não mudam.

## Pronto quando

**Logs**
- [ ] Um erro não previsto gera uma linha só, com `error_type`, `route`, `status` e `stack_trace`. O uvicorn não registra a mesma exceção de novo
- [ ] O stack trace traz arquivo, linha e função, também das exceções encadeadas, sem a mensagem nem o texto da linha
- [ ] A proteção vale para qualquer logger, inclusive de bibliotecas, no console e no que é enviado ao Loki
- [ ] Uma função que não existe no jogo gera uma linha `ERROR`, sem o nome recebido, e a resposta continua 500
- [ ] Um pedido malformado gera uma linha `INFO`, com `route`, `status` e `error_type`, e a resposta 422 continua igual

**Traces**
- [ ] A mensagem de uma exceção não tratada não aparece no evento nem na descrição do status
- [ ] A falha na chamada à OpenAI grava só o tipo no trace e gera uma linha `ERROR`
- [ ] Os traces são conferidos com exportador em memória, em um processo à parte, sem coletor

**Conferência**
- [ ] A conferência do 01 inteira não acusa nenhum problema. Se o ticket 03 ainda não estiver feito, só os casos dele continuam
- [ ] As conferências da limpeza, do isolamento entre alunos e do isolamento dos adversários não acusam diferença nas respostas
