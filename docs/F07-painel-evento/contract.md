# Contract — F07 Painel do evento

## Prerequisites
- **Runtime services**: `./scripts/up.sh` com F01–F06 integradas (`GATEWAY_MODE=default`).
- **Persistent state**: seed; `KEY=catraca-demo-partner-key`.
- **External dependencies**: `curl --noproxy '*'`, `xargs`, Playwright.

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0.

## Coverage Manifest
| AC | Itens |
|---|---|
| F07-AC1 | F07-UI-01, F07-HTTP-01 |
| F07-AC2 | F07-HTTP-01, F07-HTTP-02, F07-HTTP-03 |
| F07-AC3 | F07-HTTP-03 |
| F07-AC4 | F07-HTTP-04 |
| X-F02-F07-1 | F07-HTTP-04, F07-UI-01 |
| X-F03-F07-1 | F07-HTTP-01, F07-HTTP-02 |
| X-F04-F07-1 | F07-UI-02 |
| X-F05-F07-1 | F07-HTTP-02, F07-HTTP-05 |
| X-F06-F07-1 | F07-HTTP-01, F07-HTTP-02, F07-HTTP-03 |
| X-F06-F07-2 | F07-HTTP-03 |

## HTTP / UI
**Verification mode:** curl (cookie jar) lendo o HTML da gestão; Playwright; conferir cada número contra `docker compose exec -T web python manage.py shell` (contagem direta de `Ticket`).

#### `F07-HTTP-01` — painel confere com o banco (R12)
- given: evento lotação 5 com 1 pending (`…0003`), 2 confirmed (1 com check-in), 1 declined, 1 confirmed estornado via cancelamento em outro evento (não afeta)
- then: página de gestão mostra Confirmados 2, Pendentes 1, Check-ins 1, Vagas disponíveis 2, Receita = 2×preço, Estornados 0; cada número igual à contagem direta no banco.

#### `F07-UI-01` — painel na interface
- when: como A abrir a gestão do evento
- then: seis rótulos e valores visíveis na página (screenshot), junto de editar/check-in/cancelar.

#### `F07-HTTP-02` — receita com preço vigente (R03, R12)
- given (ordem corrigida após relatórios #1 e #2: com a lotação cheia por C1, T2 pendente e T3, T4 só entra depois que T2 é recusado, como no passo 9 do enunciado): E1 (lotação 2, R$ 100,00) publicado; compra C1 pela vitrine/UI (participante) e T2 pela API (`…0004`, recusa em ~35 s); editar lotação para 3 (preço segue R$ 100,00); T3 API `…0001`; editar preço para R$ 150,00; aguardar T2 `declined`; T4 API `…0001`; check-in de C1
- then: após T2 `declined`: Confirmados 3, Pendentes 0, Check-ins 1, Vagas disponíveis 0, Receita `R$ 350,00`, Estornados 0.

#### `F07-HTTP-03` — cancelamento no painel (R11, R12)
- given: E3 lotação 5 R$ 50,00; T5 `…0003`, T6 `…0001` confirmado; cancelar antes de 30 s
- then: em ≤ 10 s T6 `refunded`, T5 `cancelled`; após 45 s o painel mostra Confirmados 0, Pendentes 0, Check-ins 0, Vagas disponíveis 0, Receita `R$ 0,00`, Estornados 1; E3 ausente de `/` e de `/api/partner/events`; POST de compra pela API → `404 event_not_available`; editar bloqueado.

#### `F07-HTTP-04` — acesso (R13)
- when: B abre a gestão de evento de A; participante e visitante idem
- then: B 404 sem números/nome; participante 403; visitante login.

#### `F07-UI-02` — canal vitrine no painel
- when: participante compra pela UI com `…0001`; recarregar a gestão antes e depois de ~5 s
- then: Pendentes 1 → Confirmados 1; Vagas disponíveis reflete.

#### `F07-HTTP-05` — rajada reflete no painel (R07, R12)
- when: rodada de 30 compras concorrentes em evento novo lotação 5 (duas rodadas, eventos E4 e E5)
- then: 5×`202` e 25×`409` por rodada; ≤ 10 s depois o painel mostra Confirmados 5, Vagas disponíveis 0.
