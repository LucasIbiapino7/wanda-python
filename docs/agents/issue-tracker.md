# Issue tracker: markdown local em `issues/`

Specs e tickets vivem como arquivos markdown em `issues/`, versionados no git. O backlog é do usuário: ele cola o item na conversa. O agente não cria itens novos por conta própria.

## Convenções

- Uma pasta por item, com o mesmo nome curto da branch, sem o tipo: `issues/<nome-do-item>/` (ex.: branch `feature/regras-de-desafio`, pasta `issues/regras-de-desafio/`). O agente escolhe o nome; o usuário não usa códigos.
- A spec fica em `issues/<nome-do-item>/spec.md`.
- Um arquivo por ticket: `issues/<nome-do-item>/NN-nome.md`, numerado a partir de `01` na ordem de execução. Nunca um arquivo único com todos os tickets.
- No topo de cada ticket:
  - `Status:` com `a fazer`, `fazendo` ou `feito`
  - `Bloqueado por:` com os números dos tickets (ex.: `01, 02`) ou `nada`
  - `Triagem:` com o rótulo de `triage-labels.md`, só quando `/triage` for usado
- Tickets criados por `/to-tickets` nascem com `Status: a fazer` e sem a linha `Triagem:`, mesmo que o modelo da skill use `ready-for-agent`.
- O agente muda o `Status:` para `fazendo` ao começar o ticket e para `feito` ao terminar.
- Comentários e histórico vão no fim do arquivo, sob `## Comentários`.

## Quando uma skill disser "publicar no issue tracker"

Crie o arquivo em `issues/<nome-do-item>/`, criando a pasta se preciso, seguindo as convenções acima.

## Quando uma skill disser "buscar o ticket"

Leia o arquivo no caminho indicado. O usuário normalmente passa o caminho, ou pede o próximo ticket: é o de menor número com `Status: a fazer` e sem bloqueio, na pasta do item da branch atual.

## Wayfinding (`/wayfinder`)

- **Mapa:** `issues/<nome-do-item>/map.md`, com Notas, Decisões até agora e Neblina.
- **Ticket filho:** `issues/<nome-do-item>/NN-nome.md`, com a pergunta no corpo e uma linha `Tipo:` (`research`, `prototype`, `grilling` ou `task`).
- **Bloqueio:** a linha `Bloqueado por:`. Um ticket fica desbloqueado quando todos os que ele lista estão `feito`.
- **Fronteira:** os tickets `a fazer` e desbloqueados. O de menor número vence.
- **Assumir:** marque `Status: fazendo` e salve antes de qualquer trabalho.
- **Resolver:** anexe a resposta sob `## Resposta` e marque `Status: feito`. Depois acrescente um ponteiro (resumo + link) em Decisões até agora no `map.md`.
