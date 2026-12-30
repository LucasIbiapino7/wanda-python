# 02: Toda linha no mesmo formato e com trace_id

Status: a fazer
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

Todas as linhas do serviço, inclusive as do uvicorn, saem por uma configuração só, no formato do padrão. O `trace_id` que o Java envia aparece em cada linha do pedido, com a telemetria ligada ou desligada. O padrão passa a estar escrito no repositório.

## Pronto quando

**Padrão escrito**
- [ ] O `docs/logs.md` existe, com o texto exato da spec
- [ ] No `AGENTS.md`, a convenção de log aponta para ele e mantém o uso de `%s`, e a regra inviolável sobre logs cita também os traces

**Formato**
- [ ] Existe uma configuração de log só
- [ ] Em JSON, toda linha é um JSON válido com as chaves do padrão, inclusive as do uvicorn. Em texto, a linha mostra `trace_id` e `span_id`
- [ ] Os níveis saem como `WARN` e não `WARNING`
- [ ] O log de acesso do uvicorn está desligado
- [ ] Com `DEBUG` ligado, `openai`, `httpx` e `httpcore` continuam sem registrar o código do aluno, e `SyntaxWarning` continua ignorado

**`trace_id` e telemetria**
- [ ] Com a telemetria desligada, o id do `traceparent` aparece nas linhas do pedido, e o serviço não abre conexão com o coletor
- [ ] As linhas do faxineiro não carregam o `trace_id` de nenhum pedido
- [ ] `OTEL_ENABLED` está no compose, com padrão `false`, e no `.env.example`. Um valor definido no ambiente chega ao serviço

**Conferência**
- [ ] Os casos deste ticket na conferência do 01 não acusam mais problema
- [ ] As conferências da limpeza, do isolamento entre alunos e do isolamento dos adversários não acusam diferença nas respostas
