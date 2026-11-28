# Spec — F04 Vitrine e Meus ingressos

Requisitos: `docs/PRD.md` §6 F04, ACs F04-AC1..7, cross X-F01-F04-1, X-F02-F04-1, X-F03-F04-1. Consome F01 (`participant_required`), F02 (`public_events`, `get`), F03 (`purchase_ticket`, `available_seats`, `tickets_of_user`, `LABELS`, erros).

## Decisões técnicas
- App `src/storefront/` (sem models/migrations). Rotas (`storefront/urls.py`, incluídas antes do fallback): `GET /` vitrine, `GET /eventos/<public_id>/` detalhe, `POST /eventos/<public_id>/comprar/`, `GET /meus-ingressos/`.
- Vitrine usa `events.queries.public_events()` e `tickets.services.available_seats`. Cada evento: nome, data `dd/mm/aaaa HH:MM`, local, preço `format_brl`, vagas. Sem vaga: texto `Ingressos esgotados` no card/detalhe no lugar do formulário.
- Compra: `participant_required`; formulário com `card_number`; chama `purchase_ticket(public_id, user.email, card, channel="web", buyer_user=user)`. Resultado: sucesso → 302 `/meus-ingressos/`; `SoldOut` → 409 renderizando o detalhe com `Ingressos esgotados`; `InvalidPurchase` → 400/200 com "Número do cartão inválido" (sem ingresso); `EventNotAvailable` → 404 "Evento indisponível". Visitante → login com `next`; organizador → 403.
- Detalhe de evento rascunho/cancelado/inexistente → 404 "Evento indisponível".
- Meus ingressos: `tickets_of_user(user)` ordenado por criação desc; colunas Evento, Status (`LABELS`), Código. Sem tempo real.
- Templates em `src/storefront/templates/storefront/`.

## Testes
pytest (client Django, `GATEWAY_MODE=fast` onde necessário): cada AC, isolamento entre participantes, CSRF, mensagens literais.
