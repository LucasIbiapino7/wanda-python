# 01: Conferência que mostra o vazamento

Status: a fazer
Bloqueado por: nada

Spec: `spec.md` nesta pasta.

## O que fazer

Um script de conferência que chama a API HTTP do serviço como o Java chama e mostra se a função de um aluno alcança o código de outros. Na versão de hoje ele precisa acusar o vazamento: é o que prova que as funções espiãs funcionam. Os tickets 02 e 03 rodam o mesmo script e esperam que ele não ache nada.

O script também registra as respostas atuais dos casos que a conferência da limpeza (`issues/limpeza/conferir_api.py`) não cobre. O que ela já cobre não é refeito: os tickets seguintes rodam as duas.

Script e respostas ficam nesta pasta. Não use pytest nem crie `test_*.py`. Precisa do Docker ligado e ser feito antes de qualquer mudança no código do serviço. As chamadas de testar usam a chave da OpenAI, com custo pequeno.

## Pronto quando

- [ ] As funções espiãs passam pelo filtro de código malicioso e procuram um marcador colocado no código de outros alunos, sem se limitar à pasta usada hoje
- [ ] A espionagem é conferida no testar, no enviar e no duelo, sempre com outros duelos abertos ao mesmo tempo
- [ ] A espiã do duelo procura só o código de outros duelos: o adversário do mesmo duelo está fora do escopo
- [ ] Confere se sobra script de aluno em disco depois de encerrar a sessão, de erro de execução, de tempo esgotado e de reinício do serviço com sessão aberta
- [ ] Confere se sobra container de sessão depois de encerrar, de erro e de tempo esgotado
- [ ] Inspeciona os containers em execução e registra as proteções e as montagens deles
- [ ] Registra as respostas atuais de: várias rodadas na mesma sessão, `print()` na função, texto com acento e script maior que 64 KB
- [ ] Cada verificação pode ser rodada separadamente, porque o ticket 02 só resolve o testar e o enviar
- [ ] Na versão atual, acusa o vazamento no testar, no enviar e no duelo, e os scripts de duelo que sobram
- [ ] O script apaga só os arquivos que ele mesmo criou no volume
- [ ] Este arquivo explica como repetir a conferência
- [ ] Nenhum código do serviço mudou
