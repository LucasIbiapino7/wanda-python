# 04: Repositório sem arquivos de legado

Status: feito
Bloqueado por: nada

Spec: `spec.md` nesta pasta.

## O que fazer

O repositório fica com uma única fonte de dependências (`requirements.txt`) e sem arquivos compilados versionados.

## Pronto quando

- [x] Nenhum `.pyc` está versionado
- [x] `pyproject.toml` e `poetry.lock` saíram
- [x] O README não cita Poetry nem o caminho manual, e continua explicando como configurar e rodar com Docker
- [x] O `AGENTS.md` não cita mais Poetry, `pyproject.toml` nem o caminho manual
- [x] O `requirements.txt` não mudou, a imagem é construída e o serviço sobe
- [x] Os scripts `test_*.py` locais, fora do git, continuam no lugar
