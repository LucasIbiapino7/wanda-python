# 03: Duelo sem arquivo e fim do volume

Status: a fazer
Bloqueado por: 01, 02

Spec: `spec.md` nesta pasta.

## O que fazer

O duelo também recebe o código pela entrada padrão: a primeira linha leva o script, e as seguintes continuam sendo as rodadas. Com isso ninguém mais usa o volume, e ele deixa de existir no código e no compose. A regra nova entra no `AGENTS.md`.

## Pronto quando

**Duelo**
- [ ] Com vários duelos abertos ao mesmo tempo, a espiã não acha o código de nenhum outro duelo
- [ ] O código do aluno não aparece na linha de comando do container
- [ ] O container em execução tem as mesmas proteções de antes e nenhuma montagem
- [ ] Um script maior que 64 KB funciona e não trava os outros duelos
- [ ] Se a entrega do script falhar, o container é morto e a vaga da sessão é devolvida exatamente uma vez
- [ ] Criar a sessão continua sem esperar o container ficar pronto

**Fim do volume**
- [ ] O motor não grava mais nenhum código de aluno em disco, e o volume saiu do runner e do `docker-compose.yml`
- [ ] A regra da spec está nas "Regras invioláveis" do `AGENTS.md`

**Conferência**
- [ ] A conferência do ticket 01 passa inteira, incluindo o reinício do serviço com sessão aberta
- [ ] A conferência da limpeza e as respostas registradas no ticket 01 não acusam diferença
- [ ] O volume `wanda_runner_tmp` foi removido da máquina local, depois de subir a versão nova

**Com o usuário**
- [ ] Testar, enviar e duelar na tela, com Java e Python rodando
- [ ] O usuário foi lembrado de remover o volume no servidor depois do deploy (limpeza recomendada, veja a spec)
