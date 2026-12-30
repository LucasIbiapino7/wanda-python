# 02: Toda linha no mesmo formato e com trace_id

Status: feito
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

Todas as linhas do serviço, inclusive as do uvicorn, saem por uma configuração só, no formato do padrão. O `trace_id` que o Java envia aparece em cada linha do pedido, com a telemetria ligada ou desligada. O padrão passa a estar escrito no repositório.

## Pronto quando

**Padrão escrito**
- [x] O `docs/logs.md` existe, com o texto exato da spec
- [x] No `AGENTS.md`, a convenção de log aponta para ele e mantém o uso de `%s`, e a regra inviolável sobre logs cita também os traces

**Formato**
- [x] Existe uma configuração de log só
- [x] Em JSON, toda linha é um JSON válido com as chaves do padrão, inclusive as do uvicorn. Em texto, a linha mostra `trace_id` e `span_id`
- [x] Os níveis saem como `WARN` e não `WARNING`
- [x] O log de acesso do uvicorn está desligado
- [x] Com `DEBUG` ligado, `openai`, `httpx` e `httpcore` continuam sem registrar o código do aluno, e `SyntaxWarning` continua ignorado

**`trace_id` e telemetria**
- [x] Com a telemetria desligada, o id do `traceparent` aparece nas linhas do pedido, e o serviço não abre conexão com o coletor
- [x] As linhas do faxineiro não carregam o `trace_id` de nenhum pedido
- [x] `OTEL_ENABLED` está no compose, com padrão `false`, e no `.env.example`. Um valor definido no ambiente chega ao serviço

**Conferência**
- [x] Os casos deste ticket na conferência do 01 não acusam mais problema
- [x] As conferências da limpeza, do isolamento entre alunos e do isolamento dos adversários não acusam diferença nas respostas

## Comentários

A conferência `02` registrou quatro desvios antes da mudança em JSON com `DEBUG`. Após o rebuild, passou sem desvios em texto com `INFO` e em JSON com `DEBUG`, incluindo o faxineiro.

Uma sonda HTTP em `DEBUG`, também com `OPENAI_LOG=debug`, confirmou a correlação com `traceparent` e a ausência do marcador de código nos logs nos dois modos de telemetria. No modo ligado, usou exportadores em memória. No modo desligado, confirmou que nenhum exportador foi criado. O JSON de inicialização do uvicorn continha as sete chaves do padrão.

Os 62 cenários da limpeza passaram sem diferenças. As conferências de isolamento do código e dos adversários também passaram.
