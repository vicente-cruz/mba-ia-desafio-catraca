# Contract — F04 Vitrine e Meus ingressos

## Prerequisites
- **Runtime services**: `./scripts/up.sh` (web + worker, `GATEWAY_MODE=default`).
- **Persistent state**: seed; eventos criados por organizador A via UI/HTTP (F02) ou shell. Participante da seed `participante@catraca.test`/`Catraca@123`.
- **External dependencies**: `curl --noproxy '*'`, Playwright para UI.

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0.

## Coverage Manifest
| AC | Itens |
|---|---|
| F04-AC1 | F04-HTTP-01 |
| F04-AC2 | F04-HTTP-02, F04-UI-01 |
| F04-AC3 | F04-UI-02 |
| F04-AC4 | F04-HTTP-03 |
| F04-AC5 | F04-HTTP-04 |
| F04-AC6 | F04-HTTP-05 |
| F04-AC7 | F04-HTTP-06 |
| X-F01-F04-1 | F04-UI-02, F04-HTTP-04, F04-HTTP-06 |
| X-F02-F04-1 | F04-HTTP-01 |
| X-F03-F04-1 | F04-HTTP-02, F04-HTTP-03, F04-UI-02 |

## HTTP / UI
**Verification mode:** curl com cookie jar para HTTP; Playwright para UI.

#### `F04-HTTP-01` — vitrine pública (R02; X-F02-F04-1)
- given: eventos: rascunho D, publicado P (lotação 3, R$ 50,00), outro publicado depois marcado `cancelled` via ORM (C)
- when: GET `/` sem login; depois publicar D; depois editar o nome de P
- then: 200 mostrando P (nome, data, local, `R$ 50,00`, 3 vagas), sem D e sem C; após publicar, D aparece; nome editado aparece.
- when (cancelado sai da vitrine): antes de marcar C como `cancelled`, GET `/` com C ainda publicado; marcar C `cancelled` (ORM) e repetir GET `/`
- then (cancelado sai da vitrine): o GET anterior ao cancelamento mostra C; o GET posterior não mostra C.
- when (edição de nome e preço): editar nome E preço de P (R$ 50,00 → R$ 75,00) como organizador dono e GET `/` sem login
- then (edição de nome e preço): a vitrine mostra o novo nome e `R$ 75,00` de P (e não mais `R$ 50,00` nem o nome antigo).

#### `F04-HTTP-02` — esgotado (R07; X-F03-F04-1)
- given: evento lotação 1 com 1 ingresso pendente (compra pela vitrine com `…0003`)
- when: GET `/` e GET `/eventos/<id>/` como outro participante; POST `…/comprar/` com `…0001` (CSRF válido, página aberta antes do esgotamento)
- then: páginas mostram `Ingressos esgotados` e não oferecem o formulário; o POST responde 409 com `Ingressos esgotados`; nenhum ingresso novo.

#### `F04-UI-01` — vitrine na interface
- when: no navegador deslogado abrir `/` e o detalhe de um evento esgotado e de um com vagas
- then: card/ detalhe esgotado exibe `Ingressos esgotados` (screenshot); com vagas exibe link para entrar (visitante).

#### `F04-UI-02` — compra pela interface (R06, R08, R09)
- when: cadastrar participante novo pela UI; abrir evento (lotação ≥ 2, R$ 100,00); comprar com `4000000000000001`; abrir Meus ingressos; recarregar até 5 s
- then: logo após a compra o ingresso aparece **pendente** com evento e código (8 chars); em ≤ 5 s recarregando, **confirmado**; screenshots de ambos os estados; no shell/ORM, o `Ticket` criado (localizado pelo código exibido) tem `channel="web"`, `buyer` = o participante cadastrado e `buyer_email` = e-mail da conta.

#### `F04-HTTP-03` — pendente ocupa vaga; recusa libera (R05, R08)
- when: com lotação 1, participante compra com `4000000000000002`; GET `/eventos/<id>/` imediatamente e após 6 s
- then: imediatamente 0 vagas/`Ingressos esgotados`; após ≤ 6 s status `recusado` em Meus ingressos e 1 vaga na vitrine.

#### `F04-HTTP-04` — Meus ingressos isolado (R09)
- given: ingressos dos participantes P1 (cadastrado) e P2 (seed)
- when: GET `/meus-ingressos/` como cada um
- then: cada um vê apenas os próprios: evento, rótulo (`pendente|confirmado|recusado|cancelado|estornado`) e código; códigos do outro não aparecem.

#### `F04-HTTP-05` — erros de compra
- when: POST comprar com `card_number=123`; POST em evento rascunho; em evento inexistente `evt_zzzz9999`; POST em evento `cancelled` (publicado e depois marcado `cancelled` via ORM) com cartão válido
- then: primeiro mostra "Número do cartão inválido" e não cria ingresso; segundo e terceiro 404 com "Evento indisponível"; o POST em evento `cancelled` também responde 404 "Evento indisponível" e não cria ingresso.

#### `F04-HTTP-06` — papéis e CSRF
- when: visitante POST comprar; organizador A POST comprar e GET `/meus-ingressos/`; participante POST sem token
- then: visitante 302 `/entrar/?next=…`; organizador 403 nos dois; sem token 403; nenhum ingresso criado.
