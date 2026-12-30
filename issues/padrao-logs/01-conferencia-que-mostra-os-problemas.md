# 01: Conferência que mostra os problemas de hoje

Status: a fazer
Bloqueado por: nada

Spec: `spec.md` nesta pasta.

## O que fazer

Um script que chama a API como o Java chama, com o serviço em Docker, e confere as linhas de log que saem. Rodado agora, ele acusa os problemas descritos na spec. Isso prova que ele os enxerga, e os próximos tickets o usam para provar que sumiram. O serviço não muda.

## Pronto quando

- [ ] O script fica nesta pasta, com nome que não começa com `test_`, e parte das conferências de `issues/limpeza/` e `issues/isolar-adversarios/`
- [ ] Ele confere, para cada falha da spec, a quantidade de linhas, o nível e os campos: tempo esgotado, exceção do aluno, container derrubado de propósito, sessão inexistente, função que não existe no jogo e pedido malformado
- [ ] Ele procura marcadores do código, do `print()`, do erro, do retorno e do nome da função em todas as linhas, em dica, testar, enviar e duelo
- [ ] Ele confere o `trace_id` de um `traceparent` enviado, as linhas por rodada e o aviso ao encerrar uma sessão depois de um tempo esgotado
- [ ] Os casos de cada ticket seguinte (02, 03 e 04) podem ser rodados em separado
- [ ] Os casos independentes rodam ao mesmo tempo, dentro do limite de vagas, e a conferência termina em cerca de um minuto
- [ ] Rodado no serviço atual, ele acusa os problemas da spec, e o resultado fica registrado em Comentários
