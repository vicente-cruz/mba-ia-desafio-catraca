# Spec — F03 Núcleo de compras e pagamentos

Requisitos: `docs/PRD.md` §6 F03, ACs F03-AC1..14, cross X-F01-F03-1, X-F02-F03-1..4. Consome F01 (User) e F02 (`Event`, `lock_event`, `capacity.register_occupancy_provider`, constantes de status).

## Decisões técnicas
- App `src/tickets/`. Sem rotas públicas.
- Modelos (migration única `tickets/0001`):
  - `Ticket`: `public_id` (`tkt_` + 8 `a-z0-9`, único), `event` FK (PROTECT), `code` (CharField 8, **UNIQUE**), `status` (`pending|confirmed|declined|cancelled|refunded`), `price_cents` (snapshot), `channel` (`web|api`), `buyer` FK nullable ao User (SET_NULL), `buyer_email`, `checked_in` bool (default False), `checked_in_at` nullable, timestamps. Índices: `(event, status)`.
  - `PaymentJob`: `ticket` OneToOne, `outcome` (`approved|declined`), `due_at` (indexado), `state` (`scheduled|applied|discarded`), `processed_at`. O número do cartão **nunca** é gravado.
- `tickets/statuses.py`: constantes, `LABELS = {pending:"pendente", confirmed:"confirmado", declined:"recusado", cancelled:"cancelado", refunded:"estornado"}`, `OCCUPYING = (pending, confirmed)`.
- `tickets/gateway.py`: `plan(card_number, mode) -> (outcome, delay_seconds)`. Modo `default`: `…0001`→approved rápido, `…0002`→declined rápido, `…0003`→approved lento, `…0004`→declined lento, outros→declined rápido; rápido `uniform(2.0, 4.0)`, lento `uniform(30.0, 40.0)`. Modo `fast` (somente testes): rápido `0.2–0.4`, lento `1.0–1.5`. O modo vem de `settings.GATEWAY_MODE`; o código **nunca** muda o modo sozinho.
- `tickets/services.py`:
  - `purchase_ticket(event_public_id, buyer_email, card_number, *, channel, buyer_user=None) -> Ticket`. Ordem: validar cartão (`^\d{16}$`) e e-mail → `InvalidPurchase`; `transaction.atomic()`; `lock_event` (evento inexistente → `EventNotAvailable`); evento `!= published` → `EventNotAvailable`; `occupied = Ticket.objects.filter(event=…, status__in=OCCUPYING).count()` (relido após o lock); `occupied >= capacity` → `SoldOut`; criar ticket `pending` com `price_cents=event.price_cents` e código único (gerar `secrets.choice` do alfabeto `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`; tentar INSERT dentro de `savepoint`; em `IntegrityError` repetir até 10×); criar `PaymentJob(state=scheduled, due_at=now+delay, outcome)`. Retornar o ticket. O número do cartão não é logado (logar apenas `ticket_id`, `event_id`).
  - `occupied_seats(event)`, `available_seats(event)` (0 se `cancelled`), `get_ticket(public_id)`, `get_ticket_by_code(code)`, `tickets_of_user(user)`, `event_stats(event)` → dict `confirmed, pending, checked_in, refunded, revenue_cents, available`.
  - `cancel_event_tickets(event)`: exige transação ativa e lock do evento (assert `connection.in_atomic_block`); `confirmed→refunded`, `pending→cancelled` por `UPDATE`s; `checked_in` intocado; jobs desses ingressos → `discarded`.
  - `process_due_payments(now=None) -> int`: seleciona ids de jobs `scheduled` com `due_at <= now` (sem lock, limite 50); para cada job, **uma transação curta**: ler `ticket.event_id`; `lock_event`; depois `PaymentJob.objects.select_for_update().get(pk)` e `Ticket.objects.select_for_update().get(pk)`; se job não está `scheduled` → pular; se `event.status != published` ou `ticket.status != pending` → `discarded`; senão `approved→confirmed`, `declined→declined`; job `applied`. Idempotente.
- `AppConfig.ready()`: `events.capacity.register_occupancy_provider(occupied_seats)` e `common.registry.register_worker_job("payments", process_due_payments)`.
- Erros: `InvalidPurchase`, `EventNotAvailable`, `SoldOut` (em `tickets/errors.py`).

## R07 — por que não há overbooking
Compra e edição de lotação fazem `SELECT … FOR UPDATE` na linha do evento antes de contar; a segunda transação bloqueia até a primeira dar commit/rollback e, em READ COMMITTED, a contagem seguinte enxerga os ingressos já confirmados. A contagem + o INSERT ficam, portanto, serializados por evento; eventos distintos não se bloqueiam. O gateway é só um `due_at` persistido, então nenhum lock espera resposta externa.

## Testes (pytest, PostgreSQL real, `GATEWAY_MODE=fast` onde precisar de tempo)
Serviço (cada AC), rodadas de 30 threads × ≥10 eventos novos (5 sucessos/25 `SoldOut`), compra × edição de lotação concorrentes, worker (`process_due_payments` com relógio injetado e com `run_worker --once`), reinício/idempotência, descarte (evento cancelado/ingresso não pendente), `cancel_event_tickets`, snapshot de preço, ausência do cartão (varre colunas e captura de logs com caplog), distribuição do gateway (≥500 amostras por cartão).
