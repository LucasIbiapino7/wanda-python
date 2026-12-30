# 02: Testar e enviar sem arquivo

Status: a fazer
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

Quando o aluno testa ou envia a função, o código entra no container pela entrada padrão. Nenhum arquivo é gravado, e o container não monta mais o volume. Para o aluno, tudo continua como hoje.

O volume continua existindo neste ticket, porque o duelo ainda o usa.

## Pronto quando

- [ ] As espiãs do testar e do enviar não acham o código de ninguém, mesmo com duelos abertos
- [ ] Testar e enviar não gravam arquivo com código de aluno
- [ ] O código do aluno não aparece na linha de comando do container
- [ ] O container em execução tem as mesmas proteções de antes e nenhuma montagem
- [ ] Laço infinito continua sendo interrompido no mesmo tempo, sem sobrar container
- [ ] A conferência da limpeza e as respostas registradas no ticket 01 não acusam diferença
- [ ] A única diferença aceita é a da spec: o erro de carregamento enviado à IA sem o nome do arquivo e sem a linha de código citada
