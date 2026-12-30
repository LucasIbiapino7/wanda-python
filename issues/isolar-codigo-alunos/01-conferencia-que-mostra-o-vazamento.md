# 01: Conferência que mostra o vazamento

Status: feito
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
- [x] Confere se sobra script de aluno em disco depois de encerrar a sessão, de erro de execução, de tempo esgotado e de reinício do serviço com sessão aberta
- [x] Confere se sobra container de sessão depois de encerrar, de erro e de tempo esgotado
- [x] Inspeciona os containers em execução e registra as proteções e as montagens deles
- [x] Registra as respostas atuais de: várias rodadas na mesma sessão, `print()` na função, texto com acento e script maior que 64 KB
- [ ] Cada verificação pode ser rodada separadamente, porque o ticket 02 só resolve o testar e o enviar
- [ ] Na versão atual, acusa o vazamento no testar, no enviar e no duelo, e os scripts de duelo que sobram
- [x] O script apaga só os arquivos que ele mesmo criou no volume
- [x] Este arquivo explica como repetir a conferência
- [x] Nenhum código do serviço mudou

## Como repetir a conferência

Use uma instância local dedicada, com a rede externa `wanda-network` e a
chave da OpenAI já configurada para as chamadas de testar. Mantenha a
instância sem outros clientes durante as inspeções. O caso
`sobras-reinicio` reinicia o serviço com uma sessão sintética aberta.
Execute na raiz do repositório.

```powershell
docker compose up --build -d
docker compose run --rm --no-deps -T wanda-python python -B issues/isolar-codigo-alunos/conferir_api.py todos
```

Substitua `todos` por um caso, como `testar-print`, `enviar-maior-64-kib`,
`duelo-varias-rodadas`, `sobras-timeout` ou `protecao-duelo`. Use
`--help` para listar os nomes aceitos.

O script imprime JSON. Compare as entradas com o mesmo nome em
`respostas-atuais.json`. Os cenários de comportamento devem conservar as
respostas da API, com os campos gerados pela IA normalizados. Nos cenários
de proteção, confira os limites e o resultado esperado para as montagens.
Nos cenários de limpeza, `script_depois` e `container_depois` registram o que
o serviço deixou antes que a conferência limpe os recursos da própria
sessão. O script só consulta a existência do arquivo da sessão sintética
no diretório de scripts do serviço.

## Comentários

A [referência](respostas-atuais.json) registra 15 cenários executados no
Docker. O script sintético de duelo permaneceu em disco após encerramento,
erro, tempo esgotado e reinício. Os casos de encerramento, erro e tempo
esgotado terminaram sem o container da sessão. A inspeção registrou as
proteções e as montagens dos containers de testar, enviar e duelar em execução.

O ticket foi encerrado com a conferência das respostas da API, dos recursos
das sessões sintéticas e da montagem compartilhada observada pelo Docker.
A leitura por uma sessão do código de outra ficou sem reprodução. Essa
ressalva foi aceita para avançar com o ticket 02.
