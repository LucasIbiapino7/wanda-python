# Docs de domínio

Como as skills de engenharia devem consumir a documentação de domínio deste repo ao explorar o código. O repo tem um contexto só.

## Antes de explorar, leia

- **`GLOSSARY.md`** na raiz.
- **`docs/adr/`**: as ADRs que tocam a área em que você vai trabalhar.

Se algum desses arquivos não existir, **siga em silêncio**. Não aponte a ausência nem sugira criá-los de antemão. A skill `/domain-modeling` (acessada por `/grill-with-docs` e `/improve-codebase-architecture`) cria esses arquivos conforme a necessidade, quando termos ou decisões são de fato resolvidos.

## Estrutura

```
/
├── GLOSSARY.md
├── docs/adr/
│   ├── 0001-exemplo-de-decisao.md
│   └── 0002-outra-decisao.md
└── wanda_python/
```

## Use o vocabulário do glossário

Quando sua saída nomear um conceito do domínio (título de ticket, proposta de refatoração, hipótese, nome de teste), use o termo como definido no `GLOSSARY.md`. Não troque por sinônimos que o glossário evita.

Se o conceito de que você precisa ainda não está no glossário, isso é um sinal: ou você está inventando linguagem que o projeto não usa (reconsidere) ou há uma lacuna real (anote para o `/domain-modeling`).

## Aponte conflitos com ADRs

Se sua saída contradiz uma ADR existente, diga isso explicitamente em vez de passar por cima em silêncio:

> _Contradiz a ADR-0007 (…), mas vale reabrir porque…_
