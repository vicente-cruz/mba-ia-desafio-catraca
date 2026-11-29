# Contract — F03 Núcleo de compras e pagamentos

## Prerequisites
- **Runtime services**: `./scripts/up.sh` (web + worker rodando em modo `default`).
- **Persistent state**: seed da F01; organizador A cria eventos por `manage.py shell` usando `events.services` (F02) ou pela UI.
- **Configuration**: `GATEWAY_MODE=default` no ambiente do web/worker (verificar `docker compose exec -T web printenv GATEWAY_MODE`).
- **External dependencies**: `docker`; todos os itens `SVC-*` usam `docker compose exec -T web python manage.py shell -c "…"` (a venda é consumida via serviço pois F03 não expõe rotas).

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0 (inclui testes de concorrência).

## Coverage Manifest
| AC | Itens |
|---|---|
| F03-AC1 | F03-SVC-01 |
| F03-AC2 | F03-SVC-02 |
| F03-AC3 | F03-SVC-03 |
| F03-AC4 | F03-SVC-04 |
| F03-AC5 | F03-SVC-05 |
| F03-AC6 | F03-SVC-06 |
| F03-AC7 | F03-SVC-07 |
| F03-AC8 | F03-SVC-08 |
| F03-AC9 | F03-WRK-01, F03-WRK-02 |
| F03-AC10 | F03-WRK-03 |
| F03-AC11 | F03-WRK-04 |
| F03-AC12 | F03-SVC-09 |
| F03-AC13 | F03-SVC-10 |
| F03-AC14 | F03-SVC-11 |
| X-F01-F03-1 | F03-SVC-12 |
| X-F02-F03-1 | F03-SVC-13 |
| X-F02-F03-2 | F03-SVC-07 |
| X-F02-F03-3 | F03-SVC-10 |
| X-F02-F03-4 | F03-SVC-14 |

Convenção dos itens: criar eventos publicados de teste no shell com `events.services` (organizador A da seed), datas futuras. Evento "lotação N" = capacidade N.

## Service
**Verification mode:** shell Django no container web contra o PostgreSQL real.

#### `F03-SVC-01` — compra pendente sem esperar o gateway (R06)
- given: evento publicado lotação 5
- when: `purchase_ticket(..., card="4000000000000003", channel="api")` cronometrado
- then: retorna em < 1 s com `status="pending"`; existe um `PaymentJob(state=scheduled)` com `due_at` entre +30 s e +40 s; `available_seats` caiu 1.
- when (atomicidade): com `unittest.mock.patch("tickets.services.PaymentJob.objects.create", side_effect=RuntimeError("falha injetada"))`, chamar `purchase_ticket` num evento publicado e capturar a exceção
- then (atomicidade): a exceção se propaga e nenhum `Ticket` permanece no evento (`Ticket.objects.filter(event=…).count()` inalterado) nem `PaymentJob` novo, pois ticket e job são criados na mesma transação.

#### `F03-SVC-02` — id, código e preço (R09)
- when: 3 compras no mesmo evento (preço R$ 100,00)
- then: `public_id` começa com `tkt_`; `code` com 8 chars do alfabeto `A-Z2-9`, todos distintos; `price_cents == 10000`; consulta ao catálogo do Postgres (`\d tickets_ticket` ou `pg_indexes`) mostra restrição UNIQUE em `code`.

#### `F03-SVC-03` — vagas (R05)
- given: lotação 4, tickets em cada status via ORM: 1 pending, 1 confirmed, 1 declined, 1 cancelled, 1 refunded (ignorando lotação)
- then: `occupied_seats == 2`, `available_seats == 2`; com evento `cancelled` → `available_seats == 0`.

#### `F03-SVC-04` — esgotado (R07)
- given: lotação 1 com 1 pendente
- when: nova compra
- then: `SoldOut`; total de `Ticket` do evento permanece 1.

#### `F03-SVC-05` — concorrência (R07)
- when: `./scripts/gates.sh tickets -k concurrency -v` e, adicionalmente, script no shell com 30 threads/conexões × 3 eventos novos de lotação 5
- then: em todas as rodadas exatamente 5 sucessos e 25 `SoldOut`; `occupied_seats == 5`; o teste cobre ≥ 10 rodadas.

#### `F03-SVC-06` — cartão inválido e sigilo
- when: compras com `"123"`, `"400000000000000A"`, 17 dígitos, vazio
- then: `InvalidPurchase` em todas, nenhum ingresso/job criado; `grep` do número de um cartão válido usado em F03-SVC-01 em `docker compose logs web worker` → 0 ocorrências; consulta ao banco: nenhuma coluna de `tickets_ticket`/`tickets_paymentjob` contém o número (`SELECT … WHERE row::text LIKE '%4000000000000003%'` → 0 linhas).

#### `F03-SVC-07` — evento indisponível (R02; X-F02-F03-2)
- when: comprar em evento inexistente, rascunho e com `status=cancelled`
- then: `EventNotAvailable` nos três; sem ticket/job; em evento publicado a compra funciona.

#### `F03-SVC-08` — gateway no modo default (R08)
- when: chamar `gateway.plan(card, "default")` ≥ 500× para cada final `0001`,`0002`,`0003`,`0004`,`9999`
- then: outcomes: approved, declined, approved, declined, declined; atrasos ∈ [2,4] para `0001`,`0002`,`9999`, e ∈ [30,40] para `0003`,`0004` (mín/máx observados reportados).

#### `F03-WRK-01` — aprovação rápida (R08)
- given: worker em execução
- when: comprar com `…0001` e consultar a cada 0,5 s
- then: `confirmed` em ≤ 5 s após a compra.

#### `F03-WRK-02` — recusa libera vaga (R08, R05)
- given: lotação 1
- when: comprar com `…0002`; depois de ≤ 5 s
- then: ticket `declined`, `available_seats == 1`; durante a espera estava 0 e uma segunda compra deu `SoldOut`.

#### `F03-WRK-03` — idempotência e persistência
- when: comprar com `…0001`; `docker compose stop worker` antes do vencimento; esperar passar do `due_at`; `docker compose start worker`; chamar `process_due_payments()` mais 3×
- then: o ticket vira `confirmed` apenas após o worker voltar; job `applied` com um único `processed_at`; chamadas extras retornam 0 e não alteram nada.

#### `F03-WRK-04` — descarte (R11)
- when: executar os DOIS ramos, cada um com uma compra `…0001` própria e antes do vencimento: (a) pelo shell marcar o evento `cancelled` sob `lock_event` (ticket segue `pending`); (b) em outro evento publicado, marcar o ticket `cancelled` (ORM, evento segue publicado); esperar o worker em ambos
- then: em ambos os ramos o status do ticket não muda (a: `pending`; b: `cancelled`) e o job fica `discarded`.

#### `F03-SVC-09` — `cancel_event_tickets` (R11)
- given: evento com 1 confirmed, 1 confirmed com `checked_in=True`, 1 pending, 1 declined
- when: dentro de `atomic` + `lock_event`, `cancel_event_tickets(event)` (e uma chamada fora de transação)
- then: confirmed→refunded (inclusive o `checked_in=True`, que permanece `True`), pending→cancelled, declined intacto; chamada fora de `atomic` levanta erro; jobs afetados `discarded`.

#### `F03-SVC-10` — preço snapshot (R03)
- when: comprar a R$ 100,00; alterar o evento para R$ 150,00; comprar de novo
- then: primeiro `price_cents=10000`, segundo `15000`; o primeiro não muda.

#### `F03-SVC-11` — rótulos e valores
- then: `LABELS` e valores conforme PRD (`pending/pendente` … `refunded/estornado`).

#### `F03-SVC-12` — comprador (X-F01-F03-1)
- when: `buyer_user=participante da seed, channel="web"` e outra com `buyer_user=None, channel="api"`
- then: primeiro grava `buyer_id` do participante e `channel=web`; segundo `buyer_id` nulo e `channel=api`; mesmo código de serviço.

#### `F03-SVC-13` — R03 com ingressos reais (X-F02-F03-1)
- given: lotação 5; 2 pending + 1 confirmed + 1 declined + 1 cancelled + 1 refunded (ocupadas continuam 3)
- when: `update_event` com capacidade 2; 3; 4; 10
- then: 2 rejeitado ("…ocupadas (3)"); 3, 4 e 10 aceitos.

#### `F03-SVC-14` — compra × edição concorrentes (X-F02-F03-4)
- when: `./scripts/gates.sh tickets -k edit_vs_purchase -v` (threads: N compras concorrentes e edições reduzindo a lotação em passos)
- then: no fim `occupied_seats <= capacity` em todas as rodadas e nenhuma edição aceita deixou capacidade menor que ocupadas.
