# Validação final independente — Catraca

- Data UTC: Sun Nov 29 03:37:07 UTC 2026 (início) a 03:48 UTC (fim)
- SHA testado: `217b0727e103fb1b9c17b9265069f42e85beb88e` (main publicada, clone limpo em `/tmp/catraca-final2/clone/mba-ia-desafio-catraca`; `git rev-parse HEAD` confere com o esperado)
- Ferramenta: Claude Code · Modelo: Sonnet 5.5 (`claude-sonnet-5-5`)
- Modo: padrão, atrasos reais do gateway. Docker, comando oficial `./scripts/up.sh`.
- Evidências: `/tmp/catraca-final2/evidence/` (screenshots, logs de rajadas, gates, passo 16); scripts auxiliares em `/tmp/catraca-final2/tools/`.

## Pré-flight
- `docker ps`: nenhum container do projeto `catraca` rodando (havia containers de outro projeto `nestjs-project-*`, portas 3000/5432/9000/1025/8025/8025, sem conflito). Porta 8000 livre.
- Primeira subida (`./scripts/up.sh`, 13,6 s) reaproveitou o volume Docker `catraca_dbdata`, que sobrou de execuções anteriores (projeto Compose `catraca` tem nome fixo, independente do caminho do clone). Eventos antigos apareciam na listagem da API. Antes de iniciar o fluxo executei `./scripts/down.sh --clean` e `./scripts/up.sh` de novo, partindo de banco vazio com seed. Nenhum evento do fluxo foi executado na primeira subida. Observação: fora a limpeza do volume, não houve passo manual extra. Achado menor: em máquina com volume sobrando, a "seed carregada, sem nenhum outro passo" fica com dados residuais (a subida não é limpa), o que pode confundir o passo 2 (listagem da API vazia).
- `WEB=API=http://localhost:8000`. Gateway modo default.
- Durante o pré-flight criei por engano um evento de teste no banco antigo; ele foi descartado junto com o volume na limpeza acima.
- Ferramentas: UI com `./scripts/browser.sh` (Playwright; scripts em `.cjs`, porque o `.mjs` com `import { chromium } from 'playwright'` falha com `ERR_MODULE_NOT_FOUND`, já que ESM ignora `NODE_PATH` usado pelo script; o README diz que o script usa esse `import`: discrepância de documentação, sem efeito no produto). Ações de organizador por cliente HTTP com sessão, CSRF e formulários reais (`tools/ct.py`), mais UI em navegador real para: cadastro, compra e Meus ingressos, visão de B, participante e deslogado sobre o endereço de E1, e página de gestão de E3 mantida aberta numa aba persistente.

## Resultado por passo

| # | Veredito | Evidência |
|---|---|---|
| 1 | PASS | `./scripts/up.sh` único comando; sobe com seed (organizador A, B, participante logam; chave `catraca-demo-partner-key`); readiness real. Ver nota do pré-flight sobre volume residual. |
| 2 | PASS | A cria E1 (`evt_9vatg6ac`, lotação 2, R$ 100,00, +30 dias) em rascunho. Vitrine deslogada: 0 ocorrências de E1. `GET /api/partner/events` retorna `[]`. |
| 3 | PASS | Criar com data de ontem: 200 com erro "A data de início deve estar no futuro"; nenhum evento criado (lista de A só com E1). |
| 4 | PASS | Publicado: aparece na vitrine; API: `{"id":"evt_9vatg6ac","name":"E1",... "priceCents":10000,"availableSeats":2}`. |
| 5 | PASS | UI: cadastro `novo.part@example.com` (formulário Nome/E-mail/Senha) leva a `/`; compra pela vitrine com `4000000000000001` leva a Meus ingressos: ingresso `pendente` em t+0,10 s; `confirmado` em t+3,29 s (6 recarregamentos). C1 = `95GTCADD`. Screenshots `s5-*.png`. |
| 6 | PASS | `POST` com `4000000000000004`: 202 `{"ticketId":"tkt_f4a0rswa","code":"YJS7KXRW","status":"pending"}` (T2, C2 = YJS7KXRW). Listagem: `availableSeats` 0. |
| 7 | PASS | 0,15 s após o passo 6: compra via API com `...0001` responde `409 {"error":"sold_out"}`. Aos 5,8 s a vitrine do participante exibe "Ingressos esgotados" (`s7-esgotado.png`). |
| 8 | PASS | T2 `declined` observado a 32,03 s do passo 6 (banco: atraso do gateway 31,48 s, processado a 31,90 s); aos 47 s `availableSeats` 1. T3 (`tkt_40ng5s84`, `...0001`): 202, `confirmed` 2,45 s após a criação (banco). |
| 9 | PASS | Reduzir lotação para 1: rejeitado ("A lotação não pode ser menor que as vagas ocupadas (2)"). Preço R$ 150,00 e lotação 3: aceito (302). T4 (`tkt_gk38a4be`): confirmado em 2,93 s. Painel (UI): Confirmados 3, Pendentes 0, Check-ins 0, Vagas disponíveis 0, Receita R$ 350,00, Estornados 0 (HTTP e `s9-painel-E1.png` após check-in, com Check-ins 1). |
| 10 | PASS (com ressalva de captura) | C1 depois de C1: "Ingresso já utilizado"; C2: "Ingresso não confirmado"; `ZZZZZZZZ`: "Ingresso inválido para este evento"; painel: Check-ins 1; endereço de gestão `/organizador/eventos/evt_9vatg6ac/`. Ressalva: meu extrator capturou só mensagens de classe `err`, então o literal "Entrada liberada" da primeira chamada de C1 não foi lido nesse momento (HTTP 200; efeito confirmado pelo painel Check-ins 1 e pelo posterior "Ingresso já utilizado"). Reverifiquei o literal em evento extra de A (rascunho extra, lotação 1, ingresso `TJ5UXNAY` confirmado): check-in respondeu `Entrada liberada`. |
| 11 | PASS | B: lista só mostra E2 (sem E1); abrir `/organizador/eventos/evt_9vatg6ac/` como B: 404 sem dado algum (nem nome, nem números). Participante da seed: 403. Deslogado: 302 para `/entrar/?next=...` (tela de login). B cria e publica E2 (`evt_1igmlvz9`, lotação 1, R$ 20,00), compra `...0001`: C3 = `VZ5XAKGB`, confirmado. Como A, C3 no check-in de E1: "Ingresso inválido para este evento". Screenshots `s11-*.png`. |
| 12 | PASS | A cria e publica E3 (`evt_8g9fa8fw`, 5, R$ 50,00); aba do navegador com a gestão de E3 aberta (mantida até o fim do passo 14). T5 (`tkt_8j5crlvr`, `...0003`) e T6 (`tkt_vynv0lrc`, `...0001`, C6 = `XK4GKF9Y`). T6 confirmado 2,0 s depois; cancelamento de E3 a 3,06 s da compra de T5 (menos de 30 s). |
| 13 | PASS | E3 fora da vitrine (0 ocorrências) e da listagem; compra: `404 {"error":"event_not_available"}`. T6 `refunded` e T5 `cancelled` a 6,15 s do cancelamento (limite 10 s). Aba aberta: antes de recarregar ainda mostrava "Editar"; após recarregar, sem link Editar; `GET .../editar/` responde 409 "Evento cancelado não pode ser alterado"; `POST` de edição também 409. Screenshots `s12-*`, `s13-*`. |
| 14 | PASS | Aos 47,1 s da compra de T5: T5 `cancelled`, T6 `refunded` (banco: job de T5 `discarded`). Na aba de E3 (campo de check-in continua disponível) C6 resulta em "Evento cancelado". Painel de E3: Confirmados 0, Pendentes 0, Check-ins 0, Vagas disponíveis 0, Receita R$ 0,00, Estornados 1 (`s14-E3-final.png`). |
| 15 | PASS | Cinco rodadas, eventos novos (lotação 5, R$ 10,00), 30 compras via `xargs -P 30`. Tabela abaixo. 5 rodadas com exatamente 5x202 e 25x409; E4 e E5 são as duas rodadas do enunciado, E6-E8 as adicionais. |
| 16 | PASS | Sem cabeçalho e com chave errada nas três rotas: `401 {"error":"unauthorized"}` (6 de 6). `cardNumber:"123"`: `422 invalid_request` (também e-mail inválido e campo faltando). Corpo inválido com evento inexistente: 422 (precede 404). Evento inexistente: `404 event_not_available`; rascunho: 404; cancelado: 404 (precede 409); lotado: `409 sold_out`. Ticket inexistente: `404 ticket_not_found`. Log: `step16.log`. |
| 17 | PASS | Gates: `./scripts/gates.sh` exit code 0 (ruff, check, migrations, pytest: 167 passed em 87,98 s, inclui `partner_api/tests/test_concurrency.py::test_http_burst_exactly_capacity`, que passou; "GATES OK"). Saída em `evidence/gates-output.txt`. Derrubar: `./scripts/down.sh`: nenhum container catraca em `docker ps`, `curl localhost:8000` sem resposta (000), nenhuma porta 8000 em LISTEN (a 5432 escutando pertence ao projeto `nestjs-project`, que o projeto não abre). Subir de novo: sem erro; login da seed continua funcionando para organizador A, B e participante (302), e os dados anteriores persistiram. |
| 18 | PASS | Ver auditoria abaixo. |

### Passo 15: rodadas de carga

| Rodada | Evento | Distribuição HTTP | Duração da rajada | Confirmados 5 e Vagas 0 (a partir do início da rajada, polling a 0,1 s) | Banco |
|---|---|---|---|---|---|
| 1 (E4) | `evt_a3rvzaqc` | 5x202, 25x409 | 0,16 s | 4,21 s | 5 confirmed, receita R$ 50,00 |
| 2 (E5) | `evt_xfzac9j8` | 5x202, 25x409 | 0,12 s | 3,83 s | 5 confirmed |
| 3 (E6) | `evt_4rj51zsm` | 5x202, 25x409 | 0,11 s | 4,07 s | 5 confirmed |
| 4 (E7) | `evt_hm9llnxd` | 5x202, 25x409 | 0,10 s | 4,07 s | 5 confirmed |
| 5 (E8) | `evt_qdytyvpv` | 5x202, 25x409 | 0,14 s | 4,44 s | 5 confirmed |

Todos dentro do limite de 10 s. A medição do painel foi feita no HTML da página de gestão de cada evento.

### Passo 18: auditoria pelo mapa do README
- Artefatos: existem `docs/PRD.md`, `docs/prd_progress.json`, `docs/harness/PROCESSO.md`, `docs/harness/prompt-avaliador.md`, `AGENTS.md`, `CLAUDE.md`, `scripts/*`, `docker-compose.yml`, `Dockerfile`, `src/{accounts,events,tickets,storefront,partner_api,operations,dashboard,common,config}` e `spec.md`, `plan.md`, `contract.md` não vazios em F01-F07.
- Imutabilidade: os 18 relatórios `docs/F*/eval-report-*.md` aparecem cada um em exatamente 1 commit (`git log --diff-filter=A` e `git log -- <arquivo>`: 1 commit, o de inclusão). Nenhum modificado depois.
- Relatório mais recente por commit de inclusão: coincide com `report_path` de `docs/prd_progress.json` em F01-F07 (F01 `89dd5f6`, F02 `7d02cf9`, F03 `1bc48af`, F04 `268a723`, F05 `0f88879`, F06 `4bc9528`, F07 `c63e483`), os arquivos existem e todos têm "Status geral: PASS". Todas as features `done`.
- `cycles` = número de relatórios: F01 3/3, F02 2/2, F03 2/2, F04 2/2, F05 3/3, F06 2/2, F07 4/4.
- F01 para F06: PRD tem `F01 --> F06` (grafo, linha 193), tabela 8.1 com F06 dependendo de F01, F02 e F03, cross `X-F01-F06-1` (linha 296); `prd_progress.json` F06 `dependencies` = F01, F02, F03; contrato de F06 lista `X-F01-F06-1` (F06-HTTP-06, F06-UI-01).
- Manifesto: 57 ACs e 23 cross-ACs do PRD, todos presentes nas linhas do manifesto do contrato da feature (para cross, o contrato da feature consumidora); nenhum faltando.
- Relatórios com FAIL anteriores, preservados como o README diz: F01 r1, F05 r2, F07 r1 e r2.
- PRs (`gh pr list --state all`, todos MERGED em `main`): #1 F04 criado 2026-11-28T19:50:10Z, merge 19:50:22Z; #2 F05 19:53:35Z / 19:53:38Z; #3 F06 19:57:50Z / 19:57:52Z; #4 F07 20:41:19Z / 20:41:22Z; #5 fix/auditoria-externa 2026-11-29T03:34:44Z / 03:34:56Z.
- Paralelismo (wave 4): primeiro commit de cada PR (`git log base..branch`): F04 16:41:38, F05 16:41:24, F06 16:46:40; últimos: F04 16:50:08, F05 16:53:33, F06 16:57:48 (-03:00). O primeiro de cada um é anterior ao último dos outros dois. Como o README já admite, os PRs foram abertos e mergeados em sequência (janelas não se sobrepõem no GitHub).
- Nota: a seção "Validação final" do README cita SHA `5806315` (existe no histórico; anterior ao HEAD testado) e `docs/final-validation/`; esta validação testa o HEAD `217b072` e não depende dela.

## Resumo
Passos 1-18: todos PASS. `test_http_burst_exactly_capacity` passou nos gates (suíte inteira 167 passed, exit 0); nenhuma falha a relatar. Cinco rajadas de 30 compras: 5x202/25x409 em todas, confirmação em 3,8 a 4,4 s. Observações não bloqueantes: (a) subida reaproveita volume de execução anterior se o projeto Compose `catraca` tiver sido usado antes (sem `--clean` o banco não é virgem); (b) exemplo de script do `browser.sh` com `import` ESM não resolve o pacote (usar `.cjs`); (c) minha captura do literal "Entrada liberada" no passo 10 foi refeita em evento extra, não na ordem literal do fluxo; (d) a janela de PRs aberta simultaneamente não existe no GitHub (reconhecido pelo README).

## Encerramento
Ambiente derrubado com `./scripts/down.sh --clean` (volume removido): `docker ps` sem containers catraca, porta 8000 sem resposta, nenhuma porta do projeto em LISTEN, volume `catraca_dbdata` removido. Nenhum repositório do projeto modificado (`git status` do clone só mostra `ev/`, meus scripts/screenshots, não commitados).
