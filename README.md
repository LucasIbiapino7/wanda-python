# wanda-python

Microserviço Python da plataforma Wanda. Responsável pela validação e feedback do código dos alunos, execução de rounds das partidas e integração com a API da OpenAI.

---

## Pré-requisitos

- Docker
- Docker Compose

---

## Configuração

Copie o arquivo de exemplo e preencha os valores:

```bash
cp .env.example .env
```

### Variáveis de ambiente

| Variável | Descrição | Exemplo |
|---|---|---|
| `OPENAI_API_KEY` | Chave de acesso à API da OpenAI — **obrigatória** | `sk-proj-...` |
| `SERVICE_NAME` | Nome do serviço nos logs | `wanda-python` |
| `LOG_FORMAT` | Formato dos logs: `text` (dev) ou `json` (prod) | `text` |
| `LOG_LEVEL` | Nível de log | `INFO` |
| `OTEL_ENDPOINT` | Endpoint do OpenTelemetry Collector | `http://localhost:4317` |
| `OTEL_SERVICE_NAME` | Nome do serviço no OpenTelemetry | `wanda-python` |

> **Sobre a `OPENAI_API_KEY`:** a aplicação não sobe corretamente sem uma chave válida — ela é utilizada diretamente no fluxo de validação e feedback do código dos alunos.

> **Sobre o `OTEL_ENDPOINT`:** o endpoint padrão do OpenTelemetry Collector é `http://localhost:4317`. Não é obrigatório para o funcionamento da aplicação, mas se o collector não estiver rodando, erros de conexão aparecerão no terminal continuamente.

---

## Rodando com Docker

O Compose usa a rede externa `wanda-network`. Se ela não existir, crie-a antes de subir o serviço.

```bash
docker network create wanda-network
```

Construa a imagem e suba o serviço em segundo plano.

```bash
docker compose up --build -d
```

A aplicação estará disponível em `http://localhost:8000`.

Para parar o serviço, rode o comando abaixo.

```bash
docker compose down
```
