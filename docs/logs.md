# Padrão de logs

Este arquivo tem uma cópia igual no wanda-java e no wanda-python. Os dois mudam juntos.

## Formato
Mensagem em português, sem acento, e campos `chave=valor` separados por espaço, sem vírgula:
`Torneio finalizado. tournament_id=12 winner_id=7`

Em produção, cada linha é um JSON com `timestamp`, `level`, `logger`, `message`, `service`,
`trace_id`, `span_id`, `user_id` (só no Java) e `stack_trace` (só em erro inesperado).

## Níveis
- ERROR: o Wanda falhou e alguém da equipe precisa olhar.
- WARN: algo anormal que o Wanda contornou, ou acesso negado (403).
- INFO: fato concluído do produto, pedido recusado (4xx) ou falha do código do aluno.
- DEBUG: passo intermediário. Desligado em produção.

## Erros
- Cada serviço registra um erro uma vez, onde ele é tratado. Quem relança não registra.
- Uma falha que passa pelos dois serviços tem um registro em cada, com o mesmo `trace_id`.
- Erro inesperado leva `error_type` e stack trace (arquivo, linha e função), nunca a mensagem
  da exceção.

## Campos
Campo novo só entra depois de acrescentado aqui, nas duas cópias.
- Automáticos: `service`, `trace_id`, `span_id`, `user_id` (só no Java: quem fez o pedido).
- Domínio: `target_user_id` (usuário afetado, quando não é quem fez o pedido), `student_id`,
  `classroom_id`, `challenge_id`, `tournament_id`, `match_id`, `player1_id`, `player2_id`,
  `winner_id`, `session_id`, `container`, `game`, `function`.
- Falha: `error_type`, `route`, `status`, `attempts`.
- Contagens e estados simples são permitidos, em inglês (`participants`, `valid`).

## Nunca, em logs nem em traces
Nome, e-mail, código de aluno, saída ou erro dele, mensagem de exceção, texto livre (como nome
de torneio) e URL recebida. Use o padrão da rota: `/match/{id}`.
`game` e `function` só entram depois de validados.
