# 03: Falha do aluno separada de falha do Wanda

Status: feito
Bloqueado por: 02

Spec: `spec.md` nesta pasta.

## O que fazer

Em duelo, testar, enviar e dica, o nível da linha diz de quem é o problema: código do aluno em `INFO`, algo contornado em `WARN` e falha do Wanda em `ERROR`. Cada falha gera uma linha, com os campos do padrão. As respostas da API não mudam.

O ticket 06 do `wanda-java` depende deste.

## Pronto quando

**Níveis**
- [x] Todas as situações da tabela de níveis da spec saem no nível indicado
- [x] Tempo esgotado e exceção do código do aluno geram uma linha `INFO`, com `error_type`
- [x] Container derrubado no meio da rodada gera uma linha `WARN`
- [x] Container que não subiu ou não recebeu o script gera uma linha `ERROR`, e a rodada que encontra essa falha depois não a registra de novo
- [x] Encerrar a sessão depois de um tempo esgotado não gera `WARN`

**Volume**
- [x] Um duelo com várias rodadas não gera linha por rodada em `INFO`, e gera em `DEBUG`
- [x] Criar e encerrar uma sessão geram uma linha `INFO` cada
- [x] Dica, testar e enviar geram uma linha `INFO` ao concluir, com `valid`

**Campos**
- [x] Só aparecem campos da lista do `docs/logs.md`, contagens e estados simples. `nome`, `erro` e `excecao` não existem mais
- [x] `function` só aparece se existir no jogo

**Conferência**
- [x] Os casos deste ticket na conferência do 01 não acusam mais problema, e nenhum marcador aparece, inclusive com `DEBUG`
- [x] As conferências da limpeza, do isolamento entre alunos e do isolamento dos adversários não acusam diferença nas respostas
