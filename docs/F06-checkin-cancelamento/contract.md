# Contract — F06 Check-in e cancelamento

## Prerequisites
- **Runtime services**: `./scripts/up.sh` (web + worker, modo `default`).
- **Persistent state**: seed; organizador A e B; compras criadas via `purchase_ticket` no shell (`channel="api"`) pois esta feature não depende de vitrine/API.
- **External dependencies**: `curl --noproxy '*'`, Playwright (UI).

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0.

## Coverage Manifest
| AC | Itens |
|---|---|
| F06-AC1 | F06-HTTP-01, F06-UI-01 |
| F06-AC2 | F06-HTTP-02 |
| F06-AC3 | F06-HTTP-03 |
| F06-AC4 | F06-HTTP-04 |
| F06-AC5 | F06-HTTP-05 |
| F06-AC6 | F06-HTTP-06 |
| F06-AC7 | F06-SVC-01 |
| X-F02-F06-1 | F06-HTTP-06, F06-HTTP-03, F06-UI-01 |
| X-F03-F06-1 | F06-HTTP-04, F06-HTTP-05 |
| X-F03-F06-2 | F06-HTTP-01, F06-HTTP-05 |
| X-F03-F06-3 | F06-HTTP-02, F06-SVC-01 |

## HTTP / UI / Service
**Verification mode:** curl com cookie jar e CSRF; shell Django para fixtures; Playwright.

#### `F06-HTTP-01` — mensagens de check-in (R10)
- given: evento E de A (lotação 4): C1 confirmed (`…0001`, esperar), C2 pending (`…0003`), evento E' de B com ingresso C3 confirmed
- when: A faz POST `…/E/checkin/` com `C1`; `C1`; `C2`; `ZZZZZZZZ`; `C3`; `c1 ` (minúsculo+espaço)
- then: respostas exibem, nesta ordem: `Entrada liberada`, `Ingresso já utilizado`, `Ingresso não confirmado`, `Ingresso inválido para este evento`, `Ingresso inválido para este evento`, `Ingresso já utilizado`; `checkedIn` de C1 é `true` e de C2 `false`.

#### `F06-UI-01` — painéis na gestão e check-in pela UI
- when: como A abrir a página de gestão de E publicado; usar o campo de check-in; depois cancelar pelo botão
- then: formulário de check-in e botão "Cancelar evento" aparecem na página de F02; a mensagem aparece na tela; após cancelar o botão some e aparece "Evento cancelado" (screenshots).

#### `F06-HTTP-02` — check-in simultâneo (R10)
- when: 10 POSTs concorrentes (`xargs -P 10`) com o mesmo código confirmado ainda não usado
- then: exatamente 1 resposta contém `Entrada liberada` e 9 contêm `Ingresso já utilizado`.

#### `F06-HTTP-03` — cancelar, irreversível (R11)
- when: POST `…/cancelar/` num evento publicado; depois POST `…/editar/`, `…/publicar/`, novo `…/cancelar/`; e cancelar um rascunho
- given (ingressos para observar): o evento publicado tem 1 `confirmed` e 1 `pending` (`…0003`); o rascunho recebe 1 ingresso `confirmed` criado via ORM (ignorando lotação e publicação)
- then: status `cancelled`; editar/publicar 409 sem mudar nada; segundo cancelar e cancelar rascunho 409 "Só eventos publicados podem ser cancelados"; não existe rota para reabrir; após o 2º cancelamento os ingressos do evento cancelado seguem `refunded`/`cancelled` (inalterados em relação ao 1º cancelamento) e, após o cancelamento do rascunho, o rascunho segue `draft` e seu ingresso segue `confirmed`.

#### `F06-HTTP-04` — transições (R11)
- given: evento com T1 confirmed (check-in feito), T2 confirmed (sem check-in), T3 pending (`…0003`), T4 declined
- when: cancelar e medir o tempo até as mudanças
- then: em ≤ 10 s (esperado imediato): T1,T2 `refunded`, T3 `cancelled`, T4 `declined`; `checked_in` de T1 permanece `true`.

#### `F06-HTTP-05` — resposta tardia (R11)
- given: evento publicado; T5 = compra `…0003` (aprova em 30–40 s) e T6 = compra `…0001` confirmada; T7 = compra `…0001` confirmada com check-in feito antes do cancelamento; evento E' de B com ingresso C3
- when: cancelar antes de 30 s da compra de T5; consultar T5/T6 aos 5 s, 20 s e 45 s; check-in de T6 (`Evento cancelado`); no evento já cancelado, check-in de `ZZZZZZZZ`, do código de C3 (evento de B) e de T7
- then: T5 `cancelled` e T6 `refunded` durante todo o período (inclusive 45 s depois); check-in de T6 responde `Evento cancelado`; no evento cancelado, `ZZZZZZZZ` e o código de C3 respondem `Ingresso inválido para este evento` (inexistente/outro evento precede o cancelamento); o check-in de T7 (já tinha check-in e foi estornado) responde `Evento cancelado`.

#### `F06-HTTP-06` — isolamento (R13)
- when: B faz POST checkin/cancelar no evento de A; participante e visitante idem
- then: B → 404 e nenhum efeito (status e `checked_in` iguais); participante 403; visitante → login.

#### `F06-SVC-01` — concorrência com cancelamento (R07/R11)
- when: `pytest src/operations -k "cancel_vs_purchase or checkin_concurrent" -v`
- then: após o cancelamento nenhum ingresso `pending`/`confirmed` existe no evento; compras que perderam a corrida falharam com `EventNotAvailable`; check-in duplicado libera uma vez.
