# 01: Conferência que mostra os problemas de hoje

Status: feito
Bloqueado por: nada

Spec: `spec.md` nesta pasta.

## O que fazer

Um script que chama a API como o Java chama, com o serviço em Docker, e confere as linhas de log que saem. Rodado agora, ele acusa os problemas descritos na spec. Isso prova que ele os enxerga, e os próximos tickets o usam para provar que sumiram. O serviço não muda.

## Pronto quando

- [x] O script fica nesta pasta, com nome que não começa com `test_`, e parte das conferências de `issues/limpeza/` e `issues/isolar-adversarios/`
- [x] Ele confere, para cada falha da spec, a quantidade de linhas, o nível e os campos: tempo esgotado, exceção do aluno, container derrubado de propósito, sessão inexistente, função que não existe no jogo e pedido malformado
- [x] Ele procura marcadores do código, do `print()`, do erro, do retorno e do nome da função em todas as linhas, em dica, testar, enviar e duelo
- [x] Ele confere o `trace_id` de um `traceparent` enviado, as linhas por rodada e o aviso ao encerrar uma sessão depois de um tempo esgotado
- [x] Os casos de cada ticket seguinte (02, 03 e 04) podem ser rodados em separado
- [x] Os casos independentes rodam ao mesmo tempo, dentro do limite de vagas, e a conferência termina em cerca de um minuto
- [x] Rodado no serviço atual, ele acusa os problemas da spec, e o resultado fica registrado em Comentários

## Como rodar

No ambiente local, com a rede `wanda-network` e a chave da OpenAI configuradas:

```powershell
docker compose up --build -d
docker exec wanda-python python -u issues/padrao-logs/conferir_logs.py todos
```

Troque `todos` por `02`, `03` ou `04` para executar só os casos do ticket correspondente. A conferência usa o nível, o formato e o limite de sessões do ambiente do container. O código de saída é `0` sem desvios, `1` com desvios e `2` quando algum caso não pode ser concluído.

Para conferir JSON e DEBUG com telemetria desligada, rode uma instância local separada. O limite de idade menor permite observar o faxineiro em até 35 segundos.

```powershell
docker compose run --rm -d --name wanda-logs-debug -e LOG_LEVEL=DEBUG -e LOG_FORMAT=json -e OTEL_ENABLED=false -e WANDA_MAX_SESSION_AGE=1 wanda-python
try {
    docker exec wanda-logs-debug python -u issues/padrao-logs/conferir_logs.py todos --container wanda-logs-debug --faxineiro
} finally {
    docker stop wanda-logs-debug
}
```

O grupo `04` inicia uma API local em outro processo para capturar os traces em memória. Nesse processo, a OpenAI responde com um erro sintético e os exportadores não se conectam a um coletor.

## Comentários

Em Docker, sobre o serviço do commit `836b213`, com quatro vagas e telemetria desligada, o modo texto em `INFO` registrou 36 desvios em 23,3 segundos. Todos os casos foram concluídos e o script saiu com código `1`.

- Tempo esgotado, exceção do aluno e queda de container saíram como `ERROR`. A sessão inexistente saiu como `ERROR` com o campo antigo `erro`. Encerrar após o tempo esgotado gerou `WARNING`.
- Quatro rodadas produziram oito linhas `INFO`. Criação e encerramento produziram duas linhas `INFO` cada.
- O nome sintético da função inexistente apareceu no log. Cada pedido retornou HTTP 500 e gerou dois `ERROR`. O pedido malformado retornou HTTP 422 sem a linha de diagnóstico.
- O `trace_id` enviado não apareceu na criação da sessão. As linhas do uvicorn ficaram fora do formato do serviço e o log de acesso continuou ativo.
- Na sonda em memória, o marcador da mensagem da exceção inesperada apareceu no evento e no status do trace, e nos logs exportados. O evento da falha da OpenAI também continha o marcador da mensagem, além do tipo.

Em `DEBUG` com JSON, foram 39 desvios em 31,3 segundos, com todos os casos concluídos. Cada uma das quatro rodadas medidas produziu duas linhas `INFO` e nenhuma `DEBUG`. Houve linhas fora de JSON e registros JSON sem as chaves do padrão. O faxineiro registrou a sessão abandonada sem herdar o `trace_id`. Nenhum container de sessão ficou aberto.
