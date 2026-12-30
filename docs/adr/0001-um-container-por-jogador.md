# Um container por jogador no duelo

No duelo, cada jogador roda no próprio container, com as mesmas proteções e limites, e recebe só o próprio código e os próprios parâmetros. Rodando juntos, um jogador lia e trocava a função do outro, via a mão e a carta dele, e funções auxiliares de mesmo nome se misturavam. O custo aceito é o dobro de containers por duelo.

## Opções consideradas

- **Dois processos no mesmo container:** mais barato, mas não isola. Com o mesmo usuário e as proteções atuais, um processo leu a memória do outro e conseguiu encerrá-lo (conferido em 29/12/2026). Usar um usuário por processo exigiria devolver privilégios ao container.
- **Reforçar o filtro de código malicioso:** o isolamento não pode depender de prever todo código possível, e o filtro não resolve a mistura de nomes entre alunos honestos.
