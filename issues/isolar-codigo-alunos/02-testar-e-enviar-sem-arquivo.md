# 02: Testar e enviar sem arquivo

Status: feito
Bloqueado por: 01

Spec: `spec.md` nesta pasta.

## O que fazer

Quando o aluno testa ou envia a função, o código entra no container pela entrada padrão. Nenhum arquivo é gravado, e o container não monta mais o volume. Para o aluno, tudo continua como hoje.

O volume continua existindo neste ticket, porque o duelo ainda o usa.

## Pronto quando

- [x] Com dois duelos abertos, a inspeção do Docker confirma que testar e enviar não montam o volume dos duelos
- [x] Testar e enviar não gravam arquivo com código de aluno
- [x] O código do aluno não aparece na linha de comando do container
- [x] O container em execução tem as mesmas proteções de antes e nenhuma montagem
- [x] Laço infinito continua sendo interrompido no mesmo tempo, sem sobrar container
- [x] A conferência da limpeza e as respostas registradas no ticket 01 não acusam diferença
- [x] A única diferença aceita é a da spec: o erro de carregamento enviado à IA sem o nome do arquivo e sem a linha de código citada

## Comentários

Com dois duelos sintéticos abertos, a inspeção do Docker confirmou que
testar e enviar usam o comando fixo `python -`, recebem o código pela
entrada padrão e executam sem montagens. O diretório de scripts do serviço
não ganhou arquivos durante as duas chamadas. A conferência por inspeção
foi usada no lugar do cenário com funções espiãs, que ficou sem execução
conforme a ressalva do ticket 01.

Os limites de execução continuam em 5 segundos para testar e 30 segundos
para enviar. A conferência observou respostas em 5,5 e 30,3 segundos, sem
containers restantes após a remoção automática. O erro sintético de
carregamento preservou o tipo e a mensagem do erro, sem caminho do arquivo
ou trecho da linha de código.

A conferência da limpeza passou nos 62 cenários. A comparação dos 15
cenários do ticket 01 mostrou somente a remoção das montagens nos
containers de testar e enviar.
