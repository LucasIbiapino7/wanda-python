# 01: Registrar o comportamento atual

Status: feito
Bloqueado por: nada

Spec: `spec.md` nesta pasta.

## O que fazer

Um script de conferência que chama a API HTTP do serviço como o Java chama e guarda as respostas da versão de hoje. Os tickets 02 e 03 rodam o mesmo script e comparam com essas respostas. O script e as respostas ficam nesta pasta (`issues/limpeza/`). Não é um teste do projeto: não use pytest nem crie `test_*.py`.

Precisa do Docker ligado e ser feito antes de qualquer mudança no código do serviço. As chamadas de dica e de teste usam a chave da OpenAI, com custo pequeno.

## Pronto quando

- [x] Cobre dica, testar e enviar para `jokenpo1`, `jokenpo2` e `bits`, com: função correta, erro de execução, laço infinito, erro de sintaxe, assinatura errada e import proibido
- [x] Cobre sessão com funções dos dois jogos: rodada normal, erro de execução, tempo esgotado, sessão inexistente e encerramento
- [x] Compara status HTTP, `valid`, códigos de erro e mensagens fixas. O texto escrito pela IA não é comparado: só não pode vir vazio
- [x] As respostas atuais estão guardadas, e uma segunda execução sem mudar o código não acusa diferença
- [x] No fim, não sobra container de sessão aberto
- [x] O script roda casos independentes em paralelo, sem passar do limite de sessões do serviço
- [x] Nenhum código do serviço mudou

## Como repetir a conferência

Na raiz do repositório, com a chave da OpenAI já configurada para o serviço e sem duelos em andamento, rode:

```powershell
docker compose up --build -d
docker exec wanda-python python issues/limpeza/conferir_api.py comparar
```

O script compara com [respostas-atuais.json](respostas-atuais.json), registra quais campos de IA vieram preenchidos e retorna código 1 se houver diferença ou falha na conferência.

Para registrar a referência inicial, use `registrar` no lugar de `comparar` e copie o arquivo do container com `docker cp wanda-python:/app/issues/limpeza/respostas-atuais.json issues/limpeza/respostas-atuais.json`.

## Comentários

A versão atual foi registrada com 54 cenários de dica, teste e envio no estilo `SUCCINCT` e oito cenários de sessão entre Jokenpô e BITS. A comparação no Docker conferiu os 62 cenários sem diferenças e terminou sem containers de sessão abertos.
