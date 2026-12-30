# 03: Um container por jogador

Status: feito
Bloqueado por: 01, 02

Spec: `spec.md` nesta pasta. Leia também a ADR `docs/adr/0001-um-container-por-jogador.md`.

## O que fazer

No duelo, cada jogador roda no próprio container, que recebe só o código e os parâmetros dele. Os dois jogam ao mesmo tempo, dentro dos 5 s da rodada. O par ocupa uma vaga e sobe, falha e é removido como uma coisa só.

Para o Java, nada muda: mesmas rotas, campos e códigos de erro.

## Pronto quando

**Isolamento**
- [x] No Jokenpô e no BITS, nos dois sentidos, nenhuma espiã do ticket 01 lê ou troca a função do adversário, nem vê a mão ou a escolha dele
- [x] Funções auxiliares e variáveis de mesmo nome não se misturam
- [x] Uma função que esgota a própria memória encerra só o próprio container, e a sessão termina com `EXECUTION_ERROR`
- [x] Nenhum container recebe dado do adversário, nem a posição do próprio jogador

**Rodada**
- [x] Os dois jogam ao mesmo tempo: duas funções lentas, que só cabem no prazo assim, terminam sem erro
- [x] Se só um falhar, vale o erro dele. Se os dois falharem, vale o do jogador 1
- [x] O estado da função continua valendo entre as rodadas da mesma sessão
- [x] Um código sem `strategy` responde `EXECUTION_ERROR`, em qualquer posição

**O par**
- [x] Os 5 s só começam quando os dois containers confirmaram o recebimento do script
- [x] Se só um dos dois não subir ou cair, a rodada responde `EXECUTION_ERROR`
- [x] Depois de encerrar, de erro, de tempo esgotado e da queda de um só, não sobra nenhum dos dois, e a vaga volta uma única vez
- [x] O faxineiro remove os dois
- [x] 4 sessões abertas juntas respondem à primeira rodada sem erro, e a quinta espera

**Proteções**
- [x] Os dois containers têm as mesmas proteções e limites de antes e nenhuma montagem
- [x] O código do aluno não aparece na linha de comando de nenhum dos dois
- [x] A regra da spec está nas "Regras invioláveis" do `AGENTS.md`

**Conferência**
- [x] A conferência do ticket 01 não acusa mais nenhum problema, e o comportamento registrado só muda no que a spec lista em "Diferenças aceitas"
- [x] A conferência do isolamento entre alunos foi ajustada para os dois nomes de container e passa
- [x] A conferência da limpeza não acusa diferença

**Com o usuário**
- [ ] Testar, enviar e duelar na tela, nos dois jogos, com Java e Python rodando

## Comentários

- A conferência HTTP `docker exec wanda-python python issues/isolar-adversarios/conferir_duelo.py todos` passou com 17 casos, incluindo as dez respostas do ticket 02.
- Com 7 s de atraso na criação do segundo jogador, o POST de criação respondeu em 0,03 s e a primeira rodada terminou em 8,21 s.
- A falha de criação e a queda de um jogador retornaram `EXECUTION_ERROR`. Na queda, a sessão devolveu uma única vaga. No teste de memória, o Docker registrou o esgotamento só no jogador que fez a alocação.
- A queda após a primeira escolha, enquanto o outro jogador ainda rodava, retornou `EXECUTION_ERROR` e removeu o par. Ao encerrar a sessão durante a preparação, o jogador pronto foi removido antes de o Docker terminar de criar o segundo. Os eventos confirmaram a remoção do segundo logo após a criação.
- O faxineiro removeu os dois containers. Para conferir em uma instância descartável, a idade máxima foi configurada para 1 s e a remoção ocorreu na varredura de 30 s.
- A conferência de limpeza passou nos 62 cenários. A de isolamento reproduziu as mesmas 15 respostas, inspecionou as proteções do par e verificou que o Docker não armazena a saída de nenhum jogador.
- Ticket encerrado por decisão do usuário, com a conferência na tela pendente. Ela será feita no fim da Fundação (seção 1 do backlog), com Java e Python rodando.
- Depois da revisão, a conferência ganhou as espiãs, a queda de um só container (nas duas posições e na devolução da vaga) e a memória esgotada. Os 31 casos passaram, sem nenhuma interferência. O faxineiro e a preparação lenta continuam conferidos só à mão.
- A revisão também mostrou que `json`, `sys` e `os`, usados sem importar, funcionavam no duelo antigo e passaram a dar `EXECUTION_ERROR`. Foi corrigido e virou o caso `modulos_sem_import`.
