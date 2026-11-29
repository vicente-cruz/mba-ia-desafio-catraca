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
- when (variante de formato de preço): POST com os mesmos campos válidos e `price=100.00` (ponto decimal)
- then (variante): 302 para a gestão do novo evento e, no banco, `price_cents=10000` (PRD §6 F02 aceita `100,00` e `100.00`).

#### `F02-HTTP-02` — validações de criação (R01)
- when: POST com data de ontem; `capacity=0`; `capacity=abc`; `price=0`; `price=-5`; `name` vazio; `location` vazio
- then: cada um 200 com a mensagem correspondente ("A data de início deve estar no futuro", "A lotação deve ser um inteiro maior ou igual a 1", "O preço deve ser maior que zero", campo obrigatório) e nenhum evento novo no banco.

#### `F02-HTTP-03` — validações de edição (R01)
- when: POST `…/editar/` do evento criado em F02-HTTP-01 com data passada, depois com `price=150,00&capacity=3` e data futura válida
- when (repetição de F02-HTTP-02 em editar): POST `…/editar/` do mesmo evento, cada um com os demais campos válidos, com `name` vazio; `location` vazio; `capacity=0`; `capacity=abc`; `price=0`; `price=-5`
- then: primeiro 200 com mensagem e evento inalterado; segundo 302 e `price_cents=15000`, `capacity=3`; cada POST da repetição (e o de data passada) responde 200 com a mensagem correspondente (campo obrigatório, "A lotação deve ser um inteiro maior ou igual a 1", "O preço deve ser maior que zero", "A data de início deve estar no futuro") e, no banco, nome, local, lotação, preço e início do evento ficam inalterados após cada POST.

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
- when (painéis registrados e ordem): no checkout integrado, publicar o evento e `curl … | grep -o 'data-panel="[a-z]*"'` na gestão; no checkout só com F02 (ou adicionalmente), `./scripts/gates.sh events/tests -k panels` (executa `test_panels_order_and_none` e `test_manage_panels_rendered_in_order`)
- then (painéis): no checkout integrado, a gestão do evento publicado lista as seções `dashboard`, `checkin`, `cancel`, exatamente nesta ordem (registro com order 10, 20, 30; em rascunho o painel `cancel` é omitido e restam `dashboard`, `checkin`); o `pytest -k panels` passa, comprovando ordem por `order` e omissão de painel que devolve `None`.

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
- when (sem provedor): guardar `events.capacity.get_occupancy_provider()`, chamar `register_occupancy_provider(None)` e `update_event` com capacidade 1 no evento do dono (capacidade 5); restaurar o provedor guardado
- then (sem provedor): capacidade 1 aceita (sem provedor = 0 ocupadas) e persistida.
- when (lock durante a consulta): registrar um provedor de teste que, dentro da chamada, abre outra conexão (thread, fechando-a ao final) e tenta `Event.objects.select_for_update(nowait=True).get(pk=…)` do mesmo evento, e chamar `update_event`; restaurar o provedor
- then (lock durante a consulta): a tentativa `nowait` do provedor falha com `OperationalError`/`DatabaseError` (linha do evento bloqueada durante a chamada ao provedor, ou seja, a consulta ocorre sob `lock_event`) e `update_event` conclui normalmente.

#### `F02-SVC-04` — `lock_event` (protocolo R07)
- when: thread A abre `transaction.atomic()` e chama `lock_event(id)` mantendo a transação; thread B tenta `Event.objects.select_for_update(nowait=True).get(...)` e, em outro caso, `update_event`
- then: B com `nowait` falha com `OperationalError`/`DatabaseError` (linha bloqueada); `update_event` espera e conclui só após A confirmar; confirmar com `./scripts/gates.sh events -k lock`.
- when (publicar): repetir o caso de espera com `publish_event(id, dono)` em vez de `update_event` (A mantém `lock_event`; B chama `publish_event` numa thread)
- then (publicar): `publish_event` espera e conclui (status `published`) só após A confirmar a transação; antes disso a thread de B segue bloqueada.
