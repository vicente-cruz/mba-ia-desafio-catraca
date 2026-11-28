# Plano — F03
1. Modelos, migration `tickets/0001`, constantes de status e erros.
2. Gateway (`plan`) + testes de distribuição.
3. `purchase_ticket`, consultas de ocupação/vagas, provedor registrado em `ready()`; testes do serviço.
4. Concorrência: testes com threads (30×10 rodadas; compra × edição).
5. Worker: `process_due_payments`, job registrado, `cancel_event_tickets`; testes de idempotência/descarte.
6. Verificação ponta a ponta no Compose (worker real): `0001` ≤5 s, `0002` libera vaga, `0003` não bloqueia a resposta.
7. Gates verdes; commit por fase.
