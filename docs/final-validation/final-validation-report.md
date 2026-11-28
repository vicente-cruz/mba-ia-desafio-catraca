# Validação final independente — Catraca

- Data UTC: 2026-11-28 (execução 20:48–21:00 UTC)
- SHA testado (`git rev-parse HEAD` do clone limpo de https://github.com/vicente-cruz/mba-ia-desafio-catraca.git, main): `5806315f52d76f4e67ca0eb63c26d30208f22cbe`
- Ferramenta: Claude Code (subagente validador)
- Modelo: Sonnet 5.5 (id `claude-sonnet-5-5`), conforme informado pela sessão
- Clone: /tmp/catraca-final/clone/mba-ia-desafio-catraca (apenas o diretório não rastreado `_val/` foi adicionado ao clone, com o script Playwright e os screenshots). Evidências copiadas para /tmp/catraca-final/evidence/ (57 arquivos, inclui gates.log).

## Pré-flight
- Havia containers de outro projeto (nestjs-project-*, portas 3000/5432/9000/9001/1025/8025) já rodando antes; não são do Catraca e não foram tocados. Porta 8000 livre.
- `./scripts/up.sh` (sem passos extras): exit 0 em ~16 s, "Catraca no ar. WEB=http://localhost:8000 API=http://localhost:8000". Modo padrão (gateway com atrasos reais). UI conduzida por Playwright via `./scripts/browser.sh`; curl com `--noproxy '*'`.
- Observação sobre método: a página de gestão de E3 não ficou "aberta" continuamente (cada ação de navegador é uma execução separada); a página foi aberta/relida antes e depois do cancelamento.

## Resultado por passo

| Passo | Veredito |
|---|---|
| 1 | PASS |
| 2 | PASS |
| 3 | PASS |
| 4 | PASS |
| 5 | PASS |
| 6 | PASS |
| 7 | PASS |
| 8 | PASS |
| 9 | PASS |
| 10 | PASS |
| 11 | PASS |
| 12 | PASS |
| 13 | PASS |
| 14 | PASS |
| 15 | PASS |
| 16 | PASS |
| 17 | PASS |
| 18 | PASS com ressalvas (ver abaixo) |

### 1. Subida — PASS
`./scripts/up.sh` exit 0; db/web/worker Healthy; seed carregada (logins dos 3 papéis funcionaram).

### 2. E1 rascunho — PASS
A criou "E1 Jazz" (lotação 2, R$ 100,00, 15/12/2026 20:00) -> `evt_qw5pu1i9`, status rascunho. Vitrine deslogada: "Nenhum evento disponível no momento."; API `GET /api/partner/events` -> 200 `[]`.

### 3. Data de ontem — PASS
Criar evento com 27/11/2026: permanece no formulário com erro "A data de início deve estar no futuro"; lista de A só tem E1 (sem "Ontem").

### 4. Publicar E1 — PASS
Status publicado. Vitrine: "E1 Jazz ... R$ 100,00 / 2 vagas". API: `[{"id":"evt_qw5pu1i9",...,"priceCents":10000,"availableSeats":2}]`. E1=evt_qw5pu1i9.

### 5. Participante pela UI — PASS
Cadastro pela UI (ana.val@example.com) autenticou e redirecionou à vitrine. Compra com 4000000000000001 (~20:50:31): "Meus ingressos" -> `E1 Jazz | pendente | HGAET3UQ` (20:50:32 e 20:50:34); recarga às 20:50:40: `confirmado`. C1=HGAET3UQ. (O instante exato da transição não foi medido; ficou entre ~3 s e ~9 s do clique, e o gateway é 2-5 s. Ressalva leve: a janela observada por UI é folgada, mas a confirmação do T3 por API foi medida em 4 s e a do T4 em ~4 s.)

### 6. Compra API 0004 — PASS
`202 {"ticketId":"tkt_9wvjzbee","code":"849C7XD2","status":"pending"}` às 20:50:46.46; listagem imediata: E1 `availableSeats` 0. T2=tkt_9wvjzbee, C2=849C7XD2.

### 7. Antes de 30 s — PASS
(~0,5 s depois) POST com 0001 -> `409 {"error":"sold_out"}`; vitrine para o participante do passo 5 exibe "Ingressos esgotados" (sem formulário de compra).

### 8. Após ~45 s — PASS
Às 20:51:30 (43,5 s após T2, já declined; a recusa saiu antes de 45 s, dentro dos 30-40 s do gateway): `{"ticketId":"tkt_9wvjzbee",...,"status":"declined","checkedIn":false}`; E1 `availableSeats` 1. Compra T3 0001 -> 202 (tkt_hom13rvw); `pending` 20:51:31-33, `confirmed` às 20:51:34 (4 s).

### 9. Edição e painel — PASS
Lotação 1 (preço 100,00): "A lotação não pode ser menor que as vagas ocupadas (2)". Preço 150,00 + lotação 3: aceito. T4 (tkt_0fu20wri): 202, `confirmed` em ~4 s. Painel: Confirmados 3, Pendentes 0, Check-ins 0, Vagas disponíveis 0, **Receita R$ 350,00**, Estornados 0.

### 10. Check-in — PASS
C1 "Entrada liberada"; C1 de novo "Ingresso já utilizado"; C2 "Ingresso não confirmado"; ZZZZZZZZ "Ingresso inválido para este evento". Painel: Check-ins 1 (Confirmados 3). URL de gestão: `http://localhost:8000/organizador/eventos/evt_qw5pu1i9/`.

### 11. Autorização por URL — PASS
B: lista de eventos vazia ("Você ainda não tem eventos."); URL de E1 -> HTTP 404 "Not Found" (sem dados). B criou/publicou E2 (`evt_7lg0gi5n`, lotação 1, R$ 20,00); compra API 0001 -> 202, C3=YDGD4LSV. Participante da seed na URL de E1 -> HTTP 403; deslogado -> redirecionado a `/entrar/?next=...` (sem dados). A, C3 no check-in de E1 -> "Ingresso inválido para este evento".

### 12. E3 e cancelamento — PASS
A criou/publicou E3 (`evt_jh8vybv5`, lotação 5, R$ 50,00). T5 (0003) 20:52:32.53 (tkt_ym4rzeo1) e T6 (0001) 20:52:32.55 (tkt_qkw8rav7, C6=MX6KL62Z). T6 confirmed às 20:52:36; cancelamento pela UI (confirm aceito) às ~20:52:37, ou seja, ~5 s após T5 (< 30 s).

### 13. Pós-cancelamento — PASS
Às 20:52:43 (~6 s após o cancelamento): E3 fora da vitrine e da API (só E1 e E2); POST de compra -> `404 {"error":"event_not_available"}`; T6 `refunded`, T5 `cancelled`. Gestão de E3: "Evento cancelado", sem link Editar; GET `/editar/` redireciona à home (não edita).

### 14. 45 s depois — PASS
Às 20:53:24 (52 s após T5): T5 `cancelled` (e de novo às 20:53:27; T6 `refunded`). Check-in de C6: "Evento cancelado". Painel E3: Confirmados 0, Pendentes 0, Check-ins 0, Vagas disponíveis 0, Receita R$ 0,00, Estornados 1.

### 15. Concorrência — PASS (5 rodadas)
Todos os eventos novos (lotação 5, R$ 10,00, publicados pela UI por A), 30 curls simultâneos (`xargs -P 30`):
| Evento | Saída | Painel |
|---|---|---|
| E4 evt_uz8aith9 | `5 202 / 25 409` | 20:53:55 pendentes 5; às 20:54:05 (10 s): Confirmados 5, Vagas 0, Receita R$ 50,00 |
| E5 evt_5p5428l8 | `5 202 / 25 409` | às 20:54:07 (~10 s): Confirmados 5, Vagas 0 |
| E6 evt_4kk7f84k | `5 202 / 25 409` | 8 s após a rajada: Confirmados 5, Pendentes 0, Vagas 0 |
| E7 evt_xlo3yud1 | `5 202 / 25 409` | idem (8 s) |
| E8 evt_4z2d0yku | `5 202 / 25 409` | idem (8 s) |
Ressalva de método: a primeira leitura do painel de E4 e E5 ocorreu cedo demais (~2 s, Pendentes 5, Vagas 0); uma segunda leitura ~10 s após cada rajada mostrou Confirmados 5. Em E6-E8 a leitura com 8 s já mostrou 5 confirmados. O resultado do passo (5/25 e 5 confirmados em até ~10 s) vale.

### 16. Erros da API — PASS
Sem cabeçalho e com chave errada, nas 3 rotas: `401 {"error":"unauthorized"}`. `cardNumber:"123"` -> `422 invalid_request`; ticket inexistente -> `404 ticket_not_found`. Precedência: corpo inválido + evento inexistente/rascunho/cancelado -> 422; evento inexistente/rascunho/cancelado com corpo válido -> 404 `event_not_available`; esgotado com corpo válido -> 409 `sold_out`; esgotado com corpo inválido -> 422; cartão de 15 e 17 dígitos e `{}` -> 422. (Um primeiro teste de chave errada falhou por erro de quoting do meu curl, refeito corretamente.)

### 17. Gates, derrubar, subir — PASS
- `./scripts/gates.sh`: ruff, `manage.py check`, migrations ("No changes detected"), pytest **167 passed in 87.51s**, "GATES OK", **exit code 0**.
- `./scripts/down.sh` exit 0; `docker ps -a | grep catraca` vazio; `curl localhost:8000/healthz` -> 000 (sem resposta); porta 8000 sem listener. (A porta 5432 continua ocupada pelo `nestjs-project-db-1`, projeto alheio; o Compose do Catraca não a publica.)
- `./scripts/up.sh` novamente: sem erro, saudável; login A, B e participante da seed funcionaram (redirecionamento a /organizador/ e /); dados anteriores preservados (volume mantido).

### 18. Auditoria pelo mapa do README — PASS com ressalvas
- Existem: `docs/PRD.md` (R01-R13 todas citadas; seções de features, fora de escopo, grafo/waves, ACs e cross-ACs), `docs/prd_progress.json`, `AGENTS.md`, `CLAUDE.md`, `docs/harness/{PROCESSO,prompt-avaliador}.md`, `scripts/*`, `docker-compose.yml`, `Dockerfile`, e spec/plan/contract das 7 features.
- Relatórios (10): cada um aparece em exatamente 1 commit (`git log --follow --oneline`) e nenhum teve commit de modificação (`--diff-filter=M` vazio). F01: 18-45-00Z FAIL, 18-47-04Z PASS; F02..F06: 1 relatório PASS cada; F07: 20-26-03Z FAIL, 20-34-08Z FAIL, 20-40-58Z PASS. Os SHAs avaliados existem no repositório. Cada relatório traz data, SHA, ferramenta e modelo.
- `prd_progress.json`: as 7 features `done`, `report_path` existe e é o relatório mais recente de cada pasta; o último de cada feature é PASS.
- PRs (gh): #1 F04 criado 2026-11-28T19:50:10Z, mergeado 19:50:22Z; #2 F05 criado 19:53:35Z, mergeado 19:53:38Z; #3 F06 criado 19:57:50Z, mergeado 19:57:52Z; #4 F07 criado 20:41:19Z, mergeado 20:41:22Z (todos MERGED, base main; os 3 PRs da wave 4 têm 3 commits cada).
- Paralelismo (commits dos PRs): primeiros commits F04 19:41:38Z, F05 19:41:24Z, F06 19:46:40Z; últimos F04 19:50:08Z, F05 19:53:33Z, F06 19:57:48Z. O primeiro commit de cada PR é anterior ao último commit dos outros dois, portanto a condição vale contando os commits dos PRs (que incluem o commit do relatório). A "limitação" do README sobre F06 só vale excluindo os commits de relatório; é conservadora.
- Ressalvas (não bloqueiam o fluxo, mas um avaliador atento nota): (a) o horário no nome/cabeçalho de três relatórios é posterior ao horário do commit que os criou: F01 18-45-00Z (commit 18:44:19Z), F04 19:55:00Z "aprox." (commit 19:50:08Z) e F06 19:58:30Z (commit 19:57:48Z); (b) em `prd_progress.json`, `completed_at`/`updated_at` de F04, F05 e F06 (20:05-20:15Z) e F07 (20:50Z) são posteriores aos merges dos PRs correspondentes (19:50, 19:53, 19:57, 20:41Z) e `cycles` de F01 é 1, havendo 2 relatórios; (c) F01-F03 integradas sem PR (`pr: null`), compatível com o README.

## Resumo
Passos 1 a 17 passaram sem nenhuma falha no clone limpo da main (5806315) em modo padrão. As 5 rajadas de 30 compras em eventos novos deram sempre exatamente 5x202 e 25x409, com 5 confirmados em até ~10 s. Gates com exit 0 (167 testes). Derrubar e subir de novo funcionaram, e a seed continuou válida. O passo 18 passa nos critérios verificáveis (artefatos, imutabilidade dos relatórios, estado, PRs, paralelismo), com as ressalvas de consistência de timestamps listadas acima. Nada foi corrigido nem modificado no projeto. Ambiente derrubado ao final (nenhum container `catraca`, porta 8000 sem resposta).
