# Spec — F06 Check-in e cancelamento

Requisitos: `docs/PRD.md` §6 F06, ACs F06-AC1..7, cross X-F01-F06-1, X-F02-F06-1, X-F03-F06-1..3. Consome F01 (`organizer_required`, guarda de acesso das rotas), F02 (`lock_event`, `register_manage_panel`, `get_owned_event_or_404`, constantes) e F03 (`Ticket`, `get_ticket_by_code`, `cancel_event_tickets`, status).

## Decisões técnicas
- App `src/operations/` (sem models/migrations). `AppConfig.ready()` registra os painéis `checkin` (order 20) e `cancel` (order 30) via `events.registry.register_manage_panel`.
- Rotas (`operations/urls.py`, `organizer_required`): `POST /organizador/eventos/<id>/checkin/` (campo `code`), `POST /organizador/eventos/<id>/cancelar/`. Evento de outro dono/inexistente → 404 (via `get_owned_event_or_404` antes de qualquer efeito). Após o POST, redireciona (PRG) para a página de gestão guardando a mensagem na sessão (`messages`) com `Entrada liberada`/etc. exibida no painel; **ou** renderiza a página de gestão diretamente com a mensagem — a mensagem literal deve aparecer na resposta final seguida.
- `checkin(event_public_id, owner, raw_code) -> CheckinResult(message, ok)`: `transaction.atomic()`; `lock_event`; normaliza `code.strip().upper()`; precedência exata: (1) ticket não existe ou `ticket.event_id != event.id` → `Ingresso inválido para este evento`; (2) `event.status == cancelled` → `Evento cancelado`; (3) `ticket.status != confirmed` → `Ingresso não confirmado`; (4) `ticket.checked_in` → `Ingresso já utilizado`; (5) marca `checked_in=True`, `checked_in_at=now` → `Entrada liberada`. O campo de check-in permanece disponível em evento cancelado (vale a lista); o painel de cancelamento mostra "Evento cancelado" quando cancelado.
- `cancel_event(event_public_id, owner)`: `atomic`; `lock_event`; `status != published` → `CancelNotAllowed` (rascunho/cancelado; HTTP 409 + mensagem "Só eventos publicados podem ser cancelados"); define `cancelled`; chama `tickets.services.cancel_event_tickets(event)` na mesma transação. Irreversível (nenhuma rota de reabertura).
- Painel de cancelamento: botão "Cancelar evento" (POST com CSRF e confirmação via `confirm()` no cliente) apenas se `published`.
- Painel de check-in: formulário (input `code`) e área de resultado.

## Testes
pytest: precedência R10 (todas as 5 mensagens + variações de caixa/espaço), duplicado concorrente (threads), cancelamento (transições, `checked_in` preservado, irreversível), cancelar rascunho/cancelado, compra × cancelamento concorrentes, descarte de resposta tardia (rodar `process_due_payments` com relógio adiantado), R13 (404 em outro dono), papéis.
