# Contract — F05 API de parceiros

## Prerequisites
- **Runtime services**: `./scripts/up.sh` (web + worker, `GATEWAY_MODE=default`); `KEY=catraca-demo-partner-key`; `API=$WEB`.
- **Persistent state**: seed; eventos criados por organizador A (F02) via UI/HTTP ou shell.
- **External dependencies**: `curl --noproxy '*'`, `xargs`, `seq`.

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0.

## Coverage Manifest
| AC | Itens |
|---|---|
| F05-AC1 | F05-API-01 |
| F05-AC2 | F05-API-02 |
| F05-AC3 | F05-API-03 |
| F05-AC4 | F05-API-04 |
| F05-AC5 | F05-API-05 |
| F05-AC6 | F05-API-06 |
| F05-AC7 | F05-API-07 |
| X-F02-F05-1 | F05-API-02 |
| X-F03-F05-1 | F05-API-03, F05-API-06, F05-API-07, F05-API-08 |
| X-F03-F05-2 | F05-API-05, F05-API-08 |

## HTTP API
**Verification mode:** `curl -s -w '\n%{http_code}'` com `--noproxy '*'`; comparar corpo JSON e status exatos.

#### `F05-API-01` — chave
- when: as 3 rotas sem `X-Api-Key`, e com `X-Api-Key: errada` (GET events; POST purchases; GET tickets)
- when (chave precede corpo): POST `…/events/$P/purchases` sem `X-Api-Key` com corpo inválido (`{}`)
- then: 6 respostas `401` com corpo exatamente `{"error":"unauthorized"}`; e o POST sem chave com corpo inválido também responde `401 {"error":"unauthorized"}` (não `422`).

#### `F05-API-02` — listagem (R02, R05)
- given: rascunho D, publicado P (lotação 2, R$ 100,00, início no mês seguinte), cancelado C (ORM)
- then: `GET /api/partner/events` → 200 lista contendo P com `id` string, `name`, `startsAt` com offset (`-03:00`), `priceCents: 10000` (inteiro), `availableSeats: 2`; sem D nem C.

#### `F05-API-03` — compra (R06)
- when: POST `…/events/$P/purchases` `{"buyerEmail":"t2@example.com","cardNumber":"4000000000000004"}`
- then: 202 `{ticketId,code,status:"pending"}` (strings; `code` 8 chars); listagem mostra `availableSeats: 1` imediatamente.

#### `F05-API-04` — precedência de erros
- when: `cardNumber:"123"` (evento válido); corpo inválido com evento inexistente; JSON malformado; e-mail `x`; campo faltando; evento inexistente/rascunho/cancelado com corpo válido; evento lotado com corpo válido; e, para a precedência completa: (a) corpo inválido em evento lotado; (b) corpo inválido em evento rascunho; (c) evento cancelado e lotado com corpo válido
- then: 422 `{"error":"invalid_request"}` nos cinco primeiros casos (cartão `123`, evento inexistente com corpo inválido, JSON malformado, e-mail `x`, campo faltando); 404 `{"error":"event_not_available"}` para inexistente, rascunho e cancelado; 409 `{"error":"sold_out"}` para lotado; (a) 422 `invalid_request` (não 409); (b) 422 `invalid_request` (não 404); (c) 404 `event_not_available` (não 409).

#### `F05-API-05` — consulta de ingresso
- given: o ingresso "da vitrine" é comprado PELA INTERFACE WEB (Playwright via `./scripts/browser.sh`, participante logado, com `…0001`), nunca por shell/ORM; o banco (shell) serve apenas para localizar o `public_id` do ingresso pelo código exibido em Meus ingressos
- when: GET `…/tickets/$T` do ingresso de F05-API-03 e do ingresso comprado pela vitrine (UI); GET de `tkt_inexistente`; depois, com F06 integrada, check-in (POST `…/checkin/` como organizador dono do evento) do ingresso `confirmed` comprado pela vitrine e novo GET `…/tickets/$T`
- then: 200 `{"ticketId","code","eventId","status","checkedIn":false}` (status `pending` e depois `declined` após ~45 s para `…0004`; `confirmed` para `…0001` em ≤ 5 s); inexistente 404 `{"error":"ticket_not_found"}`; após o check-in, o GET do ingresso `confirmed` responde `"checkedIn":true`.

#### `F05-API-06` — rajada (R07)
- when: duas rodadas, cada uma em evento novo lotação 5: `seq 30 | xargs -P 30 -I{} curl -s -o /dev/null -w "%{http_code}\n" -X POST …/purchases -H "X-Api-Key: $KEY" -H "Content-Type: application/json" -d '{"buyerEmail":"carga{}@example.com","cardNumber":"4000000000000001"}' | sort | uniq -c`; mais 3 rodadas extras; gateway no modo padrão (`default`, atrasos reais de 2–4 s); adicionalmente o teste automatizado de concorrência: `./scripts/gates.sh src/partner_api/tests/test_concurrency.py`
- then: cada rodada exatamente `5 202` e `25 409`; após ≤ 10 s, 5 ingressos `confirmed` e `availableSeats` 0; `availableSeats` nunca negativo; em CADA uma das rodadas (as duas do fluxo e as 3 extras) o avaliador registra individualmente a distribuição de códigos HTTP e o TEMPO medido desde o início da rajada até os cinco ingressos estarem `confirmed`, que deve ser ≤ 10 s em cada rodada; o `pytest` de concorrência passa.

#### `F05-API-07` — sem conta de participante
- then: ingresso criado pela API tem `buyer` nulo e `channel=api` (shell); compra usa o mesmo `purchase_ticket` (log/inspeção do código).

#### `F05-API-08` — transições refletidas (X-F03-F05-2)
- when: compra com `…0002` e com `…0001`; consultar a cada 1 s
- then: `…0002` → `declined` em ≤ 6 s e `availableSeats` volta a subir; `…0001` → `confirmed` em ≤ 5 s.
