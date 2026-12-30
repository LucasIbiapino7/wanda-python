# 04: Erro inesperado uma vez e sem a mensagem

Status: feito
Bloqueado por: 02

Spec: `spec.md` nesta pasta.

## O que fazer

Um erro não previsto gera uma linha `ERROR`, com o tipo e o lugar em que aconteceu, sem a mensagem da exceção. O mesmo vale para os traces. Um pedido recusado por formato gera uma linha `INFO`, sem o corpo. Status e corpo das respostas não mudam.

## Pronto quando

**Logs**
- [x] Um erro não previsto gera uma linha só, com `error_type`, `route`, `status` e `stack_trace`. O uvicorn não registra a mesma exceção de novo
- [x] O stack trace traz arquivo, linha e função, também das exceções encadeadas, sem a mensagem nem o texto da linha
- [x] A proteção vale para qualquer logger, inclusive de bibliotecas, no console e no que é enviado ao Loki
- [x] Uma função que não existe no jogo gera uma linha `ERROR`, sem o nome recebido, e a resposta continua 500
- [x] Um pedido malformado gera uma linha `INFO`, com `route`, `status` e `error_type`, e a resposta 422 continua igual

**Traces**
- [x] A mensagem de uma exceção não tratada não aparece no evento nem na descrição do status
- [x] A falha na chamada à OpenAI grava só o tipo no trace e gera uma linha `ERROR`
- [x] Os traces são conferidos com exportador em memória, em um processo à parte, sem coletor

**Conferência**
- [x] A conferência do 01 inteira não acusa nenhum problema. Se o ticket 03 ainda não estiver feito, só os casos dele continuam
- [x] As conferências da limpeza, do isolamento entre alunos e do isolamento dos adversários não acusam diferença nas respostas

## Comentários

A conferência completa passou em Docker, em JSON com `DEBUG`, incluindo o faxineiro, com zero desvios e zero casos inconclusivos. A sonda em processo separado conferiu exceções encadeadas, logs de bibliotecas, falhas após o início da resposta e erros da OpenAI com exportadores em memória.

Os 62 cenários da limpeza passaram sem diferenças. As conferências de isolamento entre alunos e entre adversários também passaram. A conferência de limpeza e a rodada final de logs usaram duas tarefas de teste simultâneas.
