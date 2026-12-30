# Isolar o código entre alunos (wanda-python)

Item M-11 do backlog. Só o `wanda-python` muda: o contrato com a API Java continua igual.

## Problem Statement

A função de um aluno consegue ler o código de outros. O motor grava cada script no volume `wanda_runner_tmp`, e todos os containers de aluno montam esse volume inteiro. Os scripts de duelo nunca são apagados.

Conferido no serviço rodando, em 29/12/2026:

- Uma função que usa `pathlib` passa pelo filtro de código malicioso e lê todos os scripts do volume (62 de duelos antigos, mais o próprio).
- O script do duelo continua no volume depois de a sessão ser encerrada.
- Testar e enviar apagam o próprio arquivo no fim, mas o container deles também monta o volume inteiro. É o caminho mais fácil para espionar, porque não exige um duelo.

## Solution

O código do aluno deixa de virar arquivo. No duelo, no testar e no enviar, o script entra no container pela entrada padrão. O volume deixa de existir: não há o que ler nem o que apagar, mesmo se o serviço cair no meio de um duelo.

## User Stories

1. Como aluno, quero que nenhum colega consiga ler minha função pelos arquivos do motor, para que minha estratégia seja só minha.
2. Como aluno, quero que isso valha também com vários duelos ao mesmo tempo, para competir sem ser espionado.
3. Como aluno, quero testar, enviar e duelar como hoje, para não perceber a mudança.
4. Como responsável pelo Wanda, quero que não sobre código de aluno em disco depois de um duelo, de um erro, de um tempo esgotado ou de uma queda do serviço.
5. Como responsável pelo Wanda, quero que os scripts antigos sejam removidos, para não guardar código de aluno sem motivo.
6. Como desenvolvedor, quero uma regra escrita contra gravar código de aluno em disco, para que o problema não volte.

## Implementation Decisions

**Testar e enviar**
- O script é passado pela entrada padrão do container, e o Python de dentro o executa a partir dela.

**Duelo**
- A entrada padrão já é o canal das rodadas (um JSON por linha). A primeira linha passa a ser o script, codificado em JSON; as seguintes continuam sendo as rodadas.
- Um carregador curto e fixo, passado na linha de comando do container, lê a primeira linha e executa o script. O `exec()` dele roda dentro do container, o que o `AGENTS.md` permite.
- O código do aluno nunca vai na linha de comando do container, porque ela aparece no `docker ps` e na lista de processos do servidor.
- Se a entrega do script falhar, o container é morto e a vaga da sessão é devolvida exatamente uma vez.
- Criar a sessão continua sem esperar o container ficar pronto.

**Volume**
- Saem do runner a gravação e a remoção de arquivos, as constantes do volume e a montagem nos containers.
- Sai do `docker-compose.yml` o volume `runner_tmp`.

**Regra nova no `AGENTS.md`**, em "Regras invioláveis", gravada junto com a mudança do código:

> Código de aluno nunca é gravado em disco nem em volume: entra no container pela entrada padrão.

**Não muda**
- As proteções do container: sem rede, somente leitura, sem privilégios, limites de memória, CPU, processos e tempo.
- Rotas, campos, códigos de erro, prompts, modelo da IA e regras de log.
- O número máximo de sessões e o faxineiro.

**Diferença aceita**
- Quando o código falha ao ser carregado, o erro enviado à IA deixa de ter o nome do arquivo e a linha de código citada. O código do aluno continua indo junto.

## Testing Decisions

- **Sem pytest neste item.** Ele chega no M-02, quando estes casos viram testes automatizados.
- **Script de conferência** em `issues/isolar-codigo-alunos/`, rodando contra o serviço em Docker de verdade. O nome não pode começar com `test_`, que o `.gitignore` ignora.
- **Antes e depois:** as respostas da versão atual são registradas antes da primeira mudança e comparadas com as da versão nova. O texto escrito pela IA varia e não é comparado.
- **Espionagem:** funções espiãs, que passam pelo filtro atual, procuram um marcador colocado no código de outros alunos. Não acham nada:
  - com vários duelos abertos ao mesmo tempo;
  - no testar e no enviar, com duelos abertos.
- **Sobras:** depois de encerrar a sessão, de um erro de execução, de um tempo esgotado e de um reinício do serviço com sessão aberta, não há script de aluno em disco. Depois de encerrar, de erro e de tempo esgotado, também não sobra container de sessão.
- **Comportamento:** rodada normal, várias rodadas na mesma sessão, erro de execução, laço infinito, `print()` na função, sessão inexistente, texto com acento e um script maior que 64 KB (o tamanho do buffer da entrada padrão).
- **Proteções:** o container em execução é inspecionado e tem os mesmos limites de antes, sem nenhuma montagem.
- **Conferência final do usuário:** testar, enviar e duelar na tela, com Java e Python rodando.

## Remoção dos arquivos antigos

Tirar o volume do compose não o apaga. Ele é removido à mão, uma vez em cada máquina, depois de subir a versão nova (a antiga está usando o volume):

```
docker volume rm wanda_runner_tmp
```

- **Máquina local:** no fim do item.
- **Servidor:** pelo usuário, depois do deploy. É uma limpeza recomendada, não uma condição de segurança: com a versão nova no ar, nenhum container enxerga o volume, e o que resta é código antigo parado no disco.

## Out of Scope

- **Adversário no mesmo duelo.** Os dois jogadores rodam no mesmo processo, e um consegue ler partes da função do outro e até trocá-la (conferido em 29/12/2026). Sai do M-04 e vira item próprio, logo depois deste e **também obrigatório antes de o Wanda voltar ao ar**.
- Reforçar o filtro de código malicioso. O isolamento não depende dele.
- Os demais pontos do M-04: limite de saída, versão fixa da imagem, rota `/health` e senha entre Java e Python.
