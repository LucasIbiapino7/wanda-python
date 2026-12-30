# Isolar os adversários no duelo (wanda-python)

Item M-12 do backlog. Só o `wanda-python` muda: o contrato com a API Java continua igual. Os termos seguem o `GLOSSARY.md`. A decisão central está na ADR `docs/adr/0001-um-container-por-jogador.md`.

## Problem Statement

No duelo, as funções dos dois jogadores rodam no mesmo processo Python. Uma alcança tudo da outra, e até alunos honestos se atrapalham.

Conferido no serviço rodando, em 29/12/2026, no Jokenpô e no BITS, salvo onde indicado:

- Um jogador lê a função do adversário, nos dois sentidos.
- O jogador 2 troca a função do jogador 1, e a troca vale a partir da rodada seguinte.
- O jogador 2 vê a mão do jogador 1 e a carta que ele acabou de escolher, na mesma rodada.
- Dois alunos honestos com uma função auxiliar de mesmo nome se misturam: a do jogador 2 substitui a do jogador 1, que passa a jogar a carta errada (conferido no Jokenpô).
- Uma função que só gera um aviso do Python, como `if card1 is 'pedra'`, derruba o duelo com `EXECUTION_ERROR`, porque o aviso entra no canal das respostas (conferido no Jokenpô).

O filtro de código malicioso não impede nenhum desses casos.

## Solution

Cada jogador passa a rodar no próprio container, que recebe só o código e os parâmetros dele. A função de um jogador não alcança nada do adversário: função, mão, escolha da rodada nem execução.

## User Stories

**Aluno**

1. Como aluno, quero que o adversário não consiga ler minha função durante o duelo, para que minha estratégia seja só minha.
2. Como aluno, quero que o adversário não consiga trocar minha função, para que o resultado venha do que eu escrevi.
3. Como aluno, quero que o adversário não veja minha mão, para competir em igualdade.
4. Como aluno, quero que o adversário não veja a carta que escolhi na rodada antes de escolher a dele, para que a rodada seja justa.
5. Como aluno, quero que o adversário não consiga encerrar minha função nem gastar a memória ou a CPU dela, para não perder por interferência.
6. Como aluno, quero que essas garantias valham para o jogador 1 e para o jogador 2, para que a posição no duelo não dê vantagem.
7. Como aluno, quero que essas garantias valham no Jokenpô e no BITS.
8. Como aluno, quero usar funções auxiliares e variáveis com qualquer nome, para que minha função jogue igual contra qualquer adversário.
9. Como aluno, quero que minha função possa guardar informações entre as rodadas da mesma sessão, como hoje.
10. Como aluno, quero que um aviso do Python na minha função não derrube o duelo.
11. Como aluno, quero que um `print()` na minha função continue sem atrapalhar o duelo.
12. Como aluno, quero não receber "tempo esgotado" quando quem demorou foi o motor para preparar os containers.

**Responsável pelo Wanda**

13. Como responsável pelo Wanda, quero que uma função em laço infinito continue sendo interrompida, dentro ou fora da `strategy`.
14. Como responsável pelo Wanda, quero que nenhum container fique aberto depois de um duelo, de um erro ou de um tempo esgotado.
15. Como responsável pelo Wanda, quero que as proteções de cada container continuem iguais às de hoje.
16. Como responsável pelo Wanda, quero ajustar o número de sessões simultâneas por configuração, conforme a memória do servidor.

**Desenvolvedor**

17. Como desenvolvedor do Java, quero que as rotas, os campos e os códigos de erro atuais continuem valendo, para não precisar mudar nada.
18. Como desenvolvedor, quero uma regra escrita sobre o isolamento entre adversários, para que o problema não volte.
19. Como desenvolvedor, quero uma conferência que mostre o vazamento antes e a ausência dele depois, para confiar na mudança.

## Implementation Decisions

**Um container por jogador**
- A sessão passa a ter dois containers, um por jogador, com as mesmas proteções e os mesmos limites que o container do duelo tem hoje.
- Cada container recebe só o código do próprio jogador e, a cada rodada, só os parâmetros dele. Nenhum dado do adversário entra ali, nem a posição dele.
- O código continua entrando pela entrada padrão, com o mesmo carregador fixo: a primeira linha é o script, e as seguintes são as rodadas.
- O nome de cada container identifica a sessão e a posição do jogador (1 ou 2).
- O estado da função continua valendo entre as rodadas da mesma sessão.
- A saída de erro do container do duelo é descartada e deixa de se misturar às respostas.
- O Docker não armazena a saída dos containers do duelo (`--log-driver none`), para ela não ficar em disco.
- O código do jogador roda separado dos nomes do protocolo, mas continua podendo usar `json`, `sys` e `os` sem importar, como hoje.

**Rodada**
- Os dois jogadores jogam ao mesmo tempo, com um prazo único de 5 s para a rodada.
- Se só um falhar, vale o erro dele. Se os dois falharem, vale o do jogador 1: `EXECUTION_ERROR` se a função dele deu erro, `TIMEOUT` se ela não respondeu no prazo.
- Qualquer falha na rodada encerra a sessão, como hoje.

**Preparação dos containers**
- Criar a sessão continua sem esperar os containers ficarem prontos.
- A preparação (criar, iniciar e entregar o script aos dois) tem prazo próprio de 30 s. A primeira rodada espera por ela, e os 5 s só começam quando os dois containers confirmaram o recebimento.
- A confirmação vem antes de o código do aluno ser executado. Assim, um laço infinito fora da `strategy` conta nos 5 s da rodada e termina em `TIMEOUT`.
- Passados os 30 s, a rodada responde `EXECUTION_ERROR`, como qualquer falha de entrega.

**O par é uma coisa só**
- Se um container não subir, cair ou não receber o script, os dois são removidos, e a resposta é `EXECUTION_ERROR`.
- Encerramento, erro, tempo esgotado e faxineiro sempre removem os dois.
- A remoção continua esperando o Docker terminar de criar o container, para não sobrar um criado depois dela.

**Vagas**
- A vaga continua sendo da sessão: o par de containers ocupa uma, devolvida uma única vez.
- `WANDA_MAX_SESSIONS` mantém o nome, o padrão 4 e o significado. Ele entra no compose, que hoje não o repassa ao serviço, e no `.env.example`.

**Regra nova no `AGENTS.md`**, em "Regras invioláveis", gravada junto com a mudança do código:

> No duelo, cada jogador roda no próprio container, que recebe só o código e os parâmetros dele. Nada do adversário entra ali.

**Não muda**
- Rotas, campos, códigos de erro, testar, enviar, dicas, prompts e modelo da IA.
- Regras dos jogos, que ficam no Java.
- Regras de log.
- Um único worker e o estado das sessões na memória do processo.

**Diferenças aceitas**
- Duas funções lentas que, somadas, passavam de 5 s agora cabem no prazo, se cada uma couber sozinha.
- Um código sem `strategy` responde `EXECUTION_ERROR`. Hoje, se for o do jogador 2, ele joga com a função do jogador 1.
- O dobro de containers por duelo: 2 no BITS e 4 no Jokenpô.

## Testing Decisions

- **Um ponto de teste só: a API HTTP**, chamada como o Java chama. O Docker entra apenas para inspecionar as proteções, conferir sobras e derrubar um container de propósito. Nada testa funções internas do runner.
- **Sem pytest neste item.** Ele chega no M-02.
- **Script de conferência** em `issues/isolar-adversarios/`, contra o serviço em Docker de verdade, com funções sintéticas. O ponto de partida são as conferências de `issues/limpeza/` e `issues/isolar-codigo-alunos/`. O nome não pode começar com `test_`, que o `.gitignore` ignora.
- **Antes e depois:** o script é escrito e rodado antes da primeira mudança no serviço, e precisa acusar os problemas. Isso prova que as funções espiãs funcionam. Depois da mudança, ele não acusa nenhum.
- Os casos rodam em separado ou todos juntos. Os que não dependem um do outro podem rodar ao mesmo tempo, dentro do limite de vagas.

**Isolamento**, nos dois jogos e nos dois sentidos. As espiãs passam pelo filtro atual e são executadas de verdade:
- ler a função do adversário, procurando um marcador colocado nela;
- trocar a função do adversário, com mais de uma rodada para a troca aparecer;
- ver a mão e a escolha do adversário na rodada;
- funções auxiliares e variáveis de mesmo nome, em funções honestas;
- uma função que esgota a própria memória encerra só o próprio container. O motor encerra a sessão em seguida, com `EXECUTION_ERROR`.

**Comportamento**
- Várias rodadas na mesma sessão e estado guardado entre elas.
- `json`, `sys` e `os` usados sem importar.
- Aviso do Python e `print()` não derrubam o duelo.
- Erro só do jogador 1, só do jogador 2 e dos dois.
- Laço infinito dentro e fora da `strategy`.
- Duas funções lentas que cabem no prazo só quando jogam ao mesmo tempo.

**Vagas**
- 4 sessões abertas juntas, com 8 containers subindo ao mesmo tempo, respondem à primeira rodada sem erro.
- A quinta sessão espera e é criada quando uma das outras termina.
- Depois de encerrar, de erro, de tempo esgotado e da queda de um só container, a vaga volta uma única vez: cabem de novo 4 sessões, e a quinta espera.

**Sobras e proteções**
- Depois de encerrar, de erro, de tempo esgotado e da queda de um só container, não sobra nenhum dos dois.
- Os dois containers têm os mesmos limites de antes e nenhuma montagem, e o código do aluno não aparece na linha de comando deles.

**O resto não mudou:** as conferências da limpeza e do isolamento entre alunos rodam de novo, sem diferença. A segunda procura o container pelo nome antigo e precisa ser ajustada para os dois nomes novos.

**Conferência final do usuário:** testar, enviar e duelar na tela, nos dois jogos, com Java e Python rodando.

## Out of Scope

- **Travamento com duelos de Jokenpô simultâneos.** O duelo de Jokenpô abre duas sessões, uma de cada vez, e cada uma ocupa uma vaga. Com 4 vagas e 4 duelos juntos, cada um segura uma e espera pela segunda. Reproduzido em 29/12/2026: nenhuma das 4 segundas sessões foi criada em 12 s, e elas só andaram quando as primeiras foram encerradas. Já existia, e este item não o melhora nem piora. Fica para o M-10, em que o Java pede o duelo inteiro em uma chamada e a causa deixa de existir. O Wanda só volta ao ar depois dele. Se isso mudar, este ponto precisa ser resolvido antes.
- **Mensagem de erro do adversário exposta (`wanda-java`).** A resposta do duelo inclui o texto do erro gerado pela função, mesmo quando ela é do adversário. Recomendado corrigir antes de o Wanda voltar ao ar.
- Informar qual jogador errou. Fica para o M-10.
- Teste de carga, que o usuário quer fazer mais à frente.
- Fila e prazo máximo na espera por vaga, limite de saída do container e os demais pontos do M-04.
- Reforçar o filtro de código malicioso. O isolamento não depende dele.

## Further Notes

**Capacidade.** Com 4 sessões são até 8 containers. Parado, cada um usou cerca de 6 MB na medição local. O teto, se todas as funções abusarem, é de 1 GB, contra 512 MB hoje.

**Tempo de subida**, medido em uma máquina local de 4 CPUs: 2 containers juntos em 1,3 s, 4 em 2,1 s, 8 em 3,8 s e 16 em 7,4 s. É por isso que a preparação sai dos 5 s da rodada.
