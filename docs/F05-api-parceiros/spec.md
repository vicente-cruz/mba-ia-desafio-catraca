# Spec — F05 API de parceiros

Requisitos: `docs/PRD.md` §6 F05, ACs F05-AC1..7, cross X-F02-F05-1, X-F03-F05-1/2. Consome F02 (`public_events`, evento) e F03 (`purchase_ticket`, `get_ticket`, `available_seats`, erros).

## Decisões técnicas
- App `src/partner_api/` (sem models/migrations). Rotas: `GET /api/partner/events`, `POST /api/partner/events/<event_id>/purchases`, `GET /api/partner/tickets/<ticket_id>`; todas `csrf_exempt`, `require` por método (outro método → 405 JSON `{"error":"method_not_allowed"}`; 401 precede 405? sim: chave primeiro).
- Decorator `partner_key_required`: compara `X-Api-Key` com `settings.PARTNER_API_KEY` via `hmac.compare_digest`; falha → `401 {"error":"unauthorized"}`.
- Compra: ordem exata após a chave: (1) corpo — JSON válido objeto, `buyerEmail` string com formato válido (Django `validate_email`), `cardNumber` string `^\d{16}$` → senão `422 invalid_request` (sem consultar o evento); (2) `purchase_ticket(..., channel="api")`; `EventNotAvailable` → `404 event_not_available`; `SoldOut` → `409 sold_out`; sucesso → `202 {"ticketId","code","status":"pending"}`. `InvalidPurchase` residual → 422.
- Eventos: `[ {id, name, startsAt (localtime ISO com offset, ex. `2026-12-05T21:00:00-03:00`), priceCents (int), availableSeats (int, R05)} ]` ordenados por `starts_at`.
- Consulta: `{ticketId, code, eventId, status, checkedIn}`; inexistente → `404 ticket_not_found`.
- Respostas `application/json`; IDs são os `public_id`.

## Testes
pytest: contrato campo a campo, 401 nas 3 rotas, precedência 422>404>409, `live_server` + threads (30 compras HTTP concorrentes, ≥ 10 rodadas, eventos novos, lotação 5 → 5×202/25×409), worker rápido (`GATEWAY_MODE=fast`) para transições.
