# Contract — F02 Gestão e publicação de eventos

## Prerequisites
- **Runtime services**: `./scripts/up.sh` (F01 já integrada).
- **Persistent state**: seed da F01 (organizador A, organizador B, participante; senha `Catraca@123`).
- **External dependencies**: `curl --noproxy '*'`, `docker`, Playwright (UI).
- **Configuration**: datas "futuras" = `$(date -d '+30 days' +%Y-%m-%dT20:00)`; "passada" = `$(date -d '-1 day' +%Y-%m-%dT20:00)`.

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0.

## Coverage Manifest
| AC | Itens |
|---|---|
| F02-AC1 | F02-HTTP-01 |
| F02-AC2 | F02-HTTP-02 |
| F02-AC3 | F02-HTTP-03 |
| F02-AC4 | F02-HTTP-04, F02-SVC-01 |
| F02-AC5 | F02-SVC-02 |
| F02-AC6 | F02-HTTP-05, F02-UI-01 |
| F02-AC7 | F02-HTTP-06 |
| F02-AC8 | F02-SVC-03 |
| F02-AC9 | F02-SVC-04 |
| F02-AC10 | F02-SVC-01 |
| X-F01-F02-1 | F02-HTTP-01, F02-HTTP-06 |

Observação: o provedor de ocupação real (F03) não existe nesta feature; F02-SVC-03 usa um provedor de teste registrado em `manage.py shell`. O critério integral de R03 é provado pelos itens de F03 (X-F02-F03-1).

## HTTP API / UI / Service
**Verification mode:** curl com cookie jar e CSRF para HTTP; `docker compose exec -T web python manage.py shell -c "…"` para Service; Playwright para UI.

#### `F02-HTTP-01` — criar evento (R01, R02) e dono
- given: logado como organizador A
- when: POST `/organizador/eventos/novo/` com `name=E1&starts_at=<futuro>&location=Bar&capacity=2&price=100,00`
- then: 302 para `/organizador/eventos/evt_XXXXXXXX/`; o evento aparece na lista de A; no banco `status=draft`, `price_cents=10000`, `organizer.email=organizador.a@…`; `public_events()` não o inclui.

#### `F02-HTTP-02` — validações de criação (R01)
- when: POST com data de ontem; `capacity=0`; `capacity=abc`; `price=0`; `price=-5`; `name` vazio; `location` vazio
- then: cada um 200 com a mensagem correspondente ("A data de início deve estar no futuro", "A lotação deve ser um inteiro maior ou igual a 1", "O preço deve ser maior que zero", campo obrigatório) e nenhum evento novo no banco.

#### `F02-HTTP-03` — validações de edição (R01)
- when: POST `…/editar/` do evento criado em F02-HTTP-01 com data passada, depois com `price=150,00&capacity=3` e data futura válida
- then: primeiro 200 com mensagem e evento inalterado; segundo 302 e `price_cents=15000`, `capacity=3`.

#### `F02-HTTP-04` — publicar
- when: POST `…/publicar/` no rascunho; repetir o POST
- then: 302 e `status=published`; segundo POST sem efeito colateral (continua `published`, sem erro 5xx).

#### `F02-SVC-01` — `public_events()` (R02)
- when: criar 1 rascunho, 1 publicado, 1 com `status=cancelled` (ORM) e chamar `events.queries.public_events()`
- then: retorna apenas o publicado.

#### `F02-SVC-02` — cancelado imutável
- given: evento `cancelled` (ORM)
- when: POST `…/editar/` e `…/publicar/` como dono; abrir a gestão
- then: ambos 409 e nenhum campo/status muda; a gestão exibe "Evento cancelado" e não exibe link/botão Editar nem Publicar.

#### `F02-HTTP-05` — página de gestão (R04)
- when: GET `/organizador/eventos/<id>/` como dono
- then: 200 com nome, local, lotação, preço `R$ 100,00`, status; URL estável (mesmo GET repetido igual); o id está na URL.

#### `F02-UI-01` — fluxo na interface
- when: no navegador como A: criar evento pela UI, ver a página de gestão, editar, publicar
- then: cada passo mostra o resultado esperado (screenshots) e o botão Publicar some após publicar.

#### `F02-HTTP-06` — isolamento e papéis (R13)
- given: evento de A (`$E`)
- when: como B: GET lista, GET `…/$E/`, GET `…/$E/editar/`, POST `…/$E/publicar/`; como participante: GET `/organizador/`; deslogado: GET `…/$E/`
- then: lista de B não contém o nome do evento de A; os três acessos de B → 404 sem nome/dados do evento no corpo; participante 403; visitante 302 `/entrar/?next=…`.

#### `F02-SVC-03` — lotação vs ocupadas (R03, via provedor de teste)
- given: no shell, `events.capacity.register_occupancy_provider(lambda e: 3)` e evento do dono com capacidade 5
- when: `update_event` com capacidade 2; com 3; com 10
- then: 2 → `CapacityBelowOccupied` ("…ocupadas (3)"); 3 e 10 aceitos. (Restaurar o provedor ao final.)

#### `F02-SVC-04` — `lock_event` (protocolo R07)
- when: thread A abre `transaction.atomic()` e chama `lock_event(id)` mantendo a transação; thread B tenta `Event.objects.select_for_update(nowait=True).get(...)` e, em outro caso, `update_event`
- then: B com `nowait` falha com `OperationalError`/`DatabaseError` (linha bloqueada); `update_event` espera e conclui só após A confirmar; confirmar com `pytest src/events -k lock`.
