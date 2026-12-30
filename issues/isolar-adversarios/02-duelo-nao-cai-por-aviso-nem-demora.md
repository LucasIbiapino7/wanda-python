# 02: Duelo não cai por aviso do Python nem por demora do motor

Status: feito
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

Duas correções no duelo, ainda com um container por sessão:

- Um aviso do Python na função do aluno deixa de se misturar às respostas e de derrubar o duelo.
- O tempo para preparar o container deixa de contar nos 5 s da rodada. A preparação tem prazo próprio de 30 s, e os 5 s contam só o jogo.

O número de sessões simultâneas também passa a ser configurável pelo compose.

## Pronto quando

**Aviso**
- [x] A função honesta que gera um aviso do Python joga o duelo até o fim

**Preparação**
- [x] Um container que demora mais de 5 s para ficar pronto não causa `TIMEOUT` na primeira rodada
- [x] O prazo de 30 s cobre criar, iniciar e entregar o script. Passado ele, a rodada responde `EXECUTION_ERROR`, e a vaga volta uma única vez
- [x] Um container cuja criação termina depois do prazo ou do encerramento também é removido
- [x] Um laço infinito fora da `strategy` continua contando nos 5 s e termina em `TIMEOUT`
- [x] Criar a sessão continua sem esperar o container ficar pronto

**Configuração**
- [x] `WANDA_MAX_SESSIONS` definido no ambiente chega ao serviço pelo compose. Sem ele, o limite é 4
- [x] A variável está no `.env.example`

**Conferência**
- [x] A conferência do ticket 01 só muda no caso do aviso
- [x] As conferências da limpeza e do isolamento entre alunos não acusam diferença

## Comentários

- `docker exec wanda-python python issues/isolar-adversarios/conferir_duelo.py todos` confirmou as nove respostas de referência e três rodadas com aviso.
- Com 7 s de atraso no `docker create` de uma instância descartável, a criação da sessão respondeu em 0,02 s e a primeira rodada em 8,51 s.
- Com 35 s de atraso, a primeira rodada respondeu `EXECUTION_ERROR` em 30,01 s. O POST seguinte ocupou a vaga liberada imediatamente, e o Docker iniciou sua criação após a anterior terminar. Um terceiro POST aguardou outra vaga. Os eventos do Docker confirmaram a criação e a remoção tanto após o prazo como após um encerramento durante a criação.
- O Compose repassou o limite 1 à instância descartável. O serviço padrão manteve quatro vagas.
- A conferência de limpeza passou nos 62 cenários. A de isolamento entre alunos reproduziu as mesmas 15 respostas do runner em `b92b90b`.
