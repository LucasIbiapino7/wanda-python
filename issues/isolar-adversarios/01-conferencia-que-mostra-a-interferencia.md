# 01: Conferência que mostra a interferência entre adversários

Status: feito
Bloqueado por: nada

Spec: `spec.md` nesta pasta.

## O que fazer

Um script de conferência que joga duelos pela API HTTP, como o Java, e mostra se a função de um jogador alcança algo do adversário. Na versão de hoje ele precisa acusar os problemas: é o que prova que as funções espiãs funcionam. Os tickets 02 e 03 rodam o mesmo script.

O script também registra o comportamento do duelo que não pode mudar. O que as conferências de `issues/limpeza/` e `issues/isolar-codigo-alunos/` já cobrem não é refeito.

Script e respostas ficam nesta pasta. Não use pytest nem crie `test_*.py`. Todo código de função é sintético e só roda pela API.

## Pronto quando

**Acusa os problemas de hoje**
- [x] No Jokenpô e no BITS, nos dois sentidos, funções espiãs tentam ler a função do adversário, trocá-la e ver a mão e a escolha dele na rodada
- [x] A tentativa de troca usa mais de uma rodada, porque o efeito aparece na seguinte
- [x] As espiãs passam pelo filtro de código malicioso atual, e o script confere isso
- [x] Duas funções honestas, com função auxiliar e variável de mesmo nome, mostram a mistura
- [x] Uma função honesta que só gera um aviso do Python mostra a queda do duelo
- [x] Cada caso diz se o problema aconteceu, e as espiãs que hoje não conseguem algo ficam registradas como tal

**Registra o que não pode mudar**
- [x] Estado guardado pela função entre rodadas da mesma sessão
- [x] Erro só do jogador 1, só do jogador 2 e dos dois
- [x] Laço infinito dentro e fora da `strategy`
- [x] A quinta sessão espera enquanto há 4 abertas e é criada quando uma termina, e a vaga volta uma única vez depois de encerrar, de erro e de tempo esgotado

**Script**
- [x] Cada caso pode ser rodado separadamente, e um comando roda todos
- [x] Casos independentes rodam ao mesmo tempo quando isso não altera o resultado nem passa do limite de vagas
- [x] Toda sessão aberta pelo script é encerrada, mesmo se um caso falhar
- [x] As respostas da versão atual estão registradas nesta pasta
- [x] Este arquivo explica como repetir a conferência
- [x] Nenhum código do serviço mudou

## Como rodar a conferência de contrato

Use uma instância local de conferência com quatro vagas e sem outras sessões abertas.
Se a rede externa ainda não existir, crie-a com `docker network create wanda-network`.
Na raiz do repositório, suba o serviço e aguarde a API responder na porta 8000:

```powershell
docker compose up --build -d
```

Depois, rode:

```powershell
docker exec wanda-python python issues/isolar-adversarios/conferir_duelo.py todos
```

Substitua `todos` por um grupo (`interferencia`, `rodadas`, `quedas` ou `vagas`) ou
por um caso. Use `--help` para ver os nomes. A saída em JSON registra as respostas da
API. O comando termina com erro se uma resposta fugir do esperado ou se houver
interferência, e nesse caso lista os casos com `"problema": true`.

As referências foram registradas no serviço baseado em `674b392`:
- [`respostas-atuais.json`](respostas-atuais.json): os nove casos de contrato.
- [`interferencia-antes.json`](interferencia-antes.json): o grupo `interferencia`, com os
  problemas da versão antiga.

O script encerra as sessões cujos IDs recebeu. Se a chamada de criação expirar
no cliente antes da resposta, o script fica sem o ID para encerrar a sessão.

## Como repetir o "antes"

Suba a versão antiga em outra instância e aponte o script para ela. Só o grupo
`interferencia` serve para essa versão.

```powershell
git worktree add ../wanda-python-antes 674b392
docker build -t wanda-python:antes ../wanda-python-antes
docker run -d --name wanda-antes --network wanda-network -v /var/run/docker.sock:/var/run/docker.sock wanda-python:antes
docker exec wanda-python python issues/isolar-adversarios/conferir_duelo.py interferencia --url http://wanda-antes:8000/api
docker rm -f wanda-antes
git worktree remove ../wanda-python-antes
```

## Comentários

- As espiãs foram acrescentadas depois dos tickets 02 e 03, fora da ordem prevista. O
  "antes" foi registrado rodando o mesmo script contra uma instância de `674b392`.
- Na versão antiga, os 11 casos de interferência acusaram problema. As oito espiãs
  funcionaram nos dois jogos e nos dois sentidos. A única coisa que não alcançaram foi a
  escolha do jogador 2 vista pelo jogador 1, que jogava antes dele.
- O caso `sonda` confere a própria espiã: ela acha os segredos quando estão no container
  dela e não acha nada quando não estão.
