# Spec — F07 Painel do evento

Requisitos: `docs/PRD.md` §6 F07, ACs F07-AC1..4, cross X-F02-F07-1, X-F03-F07-1, X-F04-F07-1, X-F05-F07-1, X-F06-F07-1/2. Consome F02 (registro de painéis, `format_brl`), F03 (`event_stats`), e valida integração com F04/F05/F06.

## Decisões técnicas
- App `src/dashboard/` (sem models/migrations). `AppConfig.ready()` registra o painel `dashboard` (order 10) via `events.registry.register_manage_panel`.
- Painel lê `tickets.services.event_stats(event)` (uma consulta agregada) e renderiza lista com rótulo/valor: `Confirmados`, `Pendentes`, `Check-ins`, `Vagas disponíveis`, `Receita` (`format_brl`), `Estornados`. Marcação: `<dl><dt>Confirmados</dt><dd data-metric="confirmed">3</dd>…</dl>`.
- Definições (R12): Confirmados = `confirmed` (inclui check-in); Pendentes = `pending`; Check-ins = `confirmed ∧ checked_in`; Vagas = R05 (0 se cancelado); Receita = Σ `price_cents` dos `confirmed`; Estornados = `refunded`. Se `event_stats` de F03 não cobrir algum campo, F07 **não** edita F03: calcula via ORM de `Ticket` read-only (anotar no relatório). Esperado: F03 já provê.
- Esta feature também concentra a verificação integrada do fluxo do avaliador (cenários dos passos 9–15 do enunciado) no contrato.

## Testes
pytest: cenários com contagens por estado, receita com preço alterado (100→150), cancelamento, check-in, dono vs outro organizador (404), canais web/API.
