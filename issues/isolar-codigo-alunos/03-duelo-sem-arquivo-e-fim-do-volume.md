# 03: Duelo sem arquivo e fim do volume

Status: feito
Bloqueado por: 01, 02

Spec: `spec.md` nesta pasta.

## O que fazer

O duelo também recebe o código pela entrada padrão: a primeira linha leva o script, e as seguintes continuam sendo as rodadas. Com isso ninguém mais usa o volume, e ele deixa de existir no código e no compose. A regra nova entra no `AGENTS.md`.

## Pronto quando

**Duelo**
- [ ] Com vários duelos abertos ao mesmo tempo, a espiã não acha o código de nenhum outro duelo
- [x] O código do aluno não aparece na linha de comando do container
- [x] O container em execução tem as mesmas proteções de antes e nenhuma montagem
- [x] Um script maior que 64 KB funciona e não trava os outros duelos
- [x] Se a entrega do script falhar, o container é morto e a vaga da sessão é devolvida exatamente uma vez
- [x] Criar a sessão continua sem esperar o container ficar pronto

**Fim do volume**
- [x] O motor não grava mais nenhum código de aluno em disco, e o volume saiu do runner e do `docker-compose.yml`
- [x] A regra da spec está nas "Regras invioláveis" do `AGENTS.md`

**Conferência**
- [x] A conferência do ticket 01 passa inteira, incluindo o reinício do serviço com sessão aberta
- [x] A conferência da limpeza e as respostas registradas no ticket 01 não acusam diferença
- [ ] O volume `wanda_runner_tmp` foi removido da máquina local, depois de subir a versão nova

**Com o usuário**
- [ ] Testar, enviar e duelar na tela, com Java e Python rodando
- [x] O usuário foi lembrado de remover o volume no servidor depois do deploy (limpeza recomendada, veja a spec)

## Comentários

A comparação no Docker passou nos 15 cenários do ticket 01, incluindo o
reinício com uma sessão aberta e as mudanças esperadas nas montagens e nos
arquivos de sessão. A conferência de limpeza passou nos 62 cenários, sem
diferenças nas respostas e sem containers de sessão abertos.

Com duelos sintéticos simultâneos, um script de 200 KiB rodou enquanto
outro carregador estava atrasado. A inspeção confirmou o comando fixo e
a ausência de montagens. A falha de entrega removeu o container e liberou
uma única vaga. O fechamento imediato, o cancelamento do fechamento e o
timeout durante a criação também foram conferidos no Docker.

A separação entre duelos foi conferida por inspeção do Docker, conforme
a ressalva do ticket 01. O volume local foi preservado por solicitação
do usuário. A conferência na tela ficou pendente porque o Java e a
interface não estavam ativos no ambiente local.
