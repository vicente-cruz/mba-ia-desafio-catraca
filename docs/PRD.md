# Catraca — PRD do MVP

> PRD próprio, derivado do brief da fundadora. Regras de negócio **R01–R13**, mensagens literais, contratos HTTP da API de parceiros e tempos do gateway são normativos e reproduzidos aqui. Este documento é autossuficiente: não depende do enunciado do curso para ser lido.

## 1. Resumo executivo

A Catraca vende ingressos para eventos pequenos (shows em bar, workshops, meetups). Organizadores (contas de seed) criam, publicam, editam e cancelam eventos, fazem check-in por código e acompanham um painel. Participantes se cadastram, compram **um ingresso por compra** pela vitrine web e consultam "Meus ingressos". Parceiros (sistemas externos) vendem pela API HTTP autenticada por chave.

O valor central é a **consistência entre features**: lotação nunca excedida mesmo sob compras simultâneas, evento cancelado que realmente bloqueia venda/entrada/estorno, painel que bate com o estado dos ingressos. O pagamento é assíncrono: a compra é respondida sem esperar o gateway (simulado), um worker aplica o resultado depois.

Como funciona em alto nível: monólito Django com templates HTML e API JSON na mesma origem, PostgreSQL e um worker Python, tudo em Docker Compose (`./scripts/up.sh`). Toda operação concorrente sobre um evento segue um protocolo único de lock de linha do evento (ver §10).

## 2. Problema e oportunidade

**Problemas (primeira tentativa descartada):**
- **Lotação furada**: um show de 100 lugares vendeu 112 ingressos num pico → falta de serialização por evento.
- **Cancelamento que não cancela**: evento cancelado seguia liberando entrada → features que não compartilhavam estado.
- **Painel mentiroso**: estorno somado como receita → definições de contagem divergentes.
- **Agentes que se auto-aprovam**: cada feature "pronta" isoladamente → sem avaliação independente nem critérios cross-feature.

**Oportunidade:** um núcleo único de compra/estado de ingresso consumido por vitrine, API, check-in, cancelamento e painel, com critérios de aceite que atravessam as features e avaliação por agente separado.

## 3. Público-alvo

- **Visitante**: sem login; vê a vitrine.
- **Participante**: cria conta (nome, e-mail, senha), entra/sai, compra e vê os próprios ingressos.
- **Organizador**: sem cadastro público; contas vêm da seed; cria e opera somente os próprios eventos.
- **Parceiro**: sistema externo, autenticado por `X-Api-Key`.

## 4. Objetivos e métricas

| Objetivo | Métrica verificável |
|---|---|
| **Garantir** a lotação sob concorrência (R07) | Em ≥ 10 rodadas de 30 compras simultâneas a eventos novos de lotação 5: sempre exatamente 5×`202` e 25×`409`; ocupadas ≤ lotação em 100% das rodadas |
| **Responder** compra sem esperar o gateway (R06) | Resposta de compra < 1 s com cartão lento (`…0003`) |
| **Confirmar** rápido no caminho feliz (R08) | Cartão `…0001`: `confirmed` em ≤ 5 s após a compra, em 100% das execuções do fluxo |
| **Propagar** cancelamento (R11) | Confirmados→estornados e pendentes→cancelados em ≤ 10 s (implementação síncrona: no mesmo commit); resposta tardia do gateway não altera nenhum |
| **Manter** painel consistente (R12) | Cada um dos 6 números do painel igual à contagem direta dos ingressos no banco em todos os cenários do fluxo do avaliador |

## 5. Histórias de usuário

### F01. Autenticação e perfis
- Como visitante, quero criar conta de participante com nome, e-mail e senha para poder comprar.
- Como usuário, quero entrar e sair para proteger meus dados.
- Como organizador, quero entrar com conta fornecida pela seed para operar meus eventos.
- Como sistema, quero impedir que participante/visitante acessem a área de organizador.

### F02. Gestão e publicação de eventos
- Como organizador, quero criar um evento (nome, data/hora, local, lotação, preço) que nasce rascunho.
- Como organizador, quero editar e publicar meu evento em uma página de gestão com URL própria.
- Como organizador, quero ver apenas meus eventos e ter acesso negado aos de outros.

### F03. Núcleo de compras e pagamentos
- Como sistema, quero criar ingresso pendente que já ocupa vaga e é respondido sem esperar o gateway.
- Como sistema, quero aplicar o resultado do gateway (confirmar/recusar liberando a vaga) por um worker persistente.
- Como sistema, quero recusar compras sem vaga, mesmo com concorrência.

### F04. Vitrine e Meus ingressos
- Como visitante, quero ver a vitrine de eventos publicados.
- Como participante, quero comprar com cartão e ver pendente→confirmado em "Meus ingressos" com evento, status e código.
- Como participante, quero ver "Ingressos esgotados" quando não há vaga.

### F05. API de parceiros
- Como parceiro, quero listar eventos à venda, comprar um ingresso e consultar um ingresso com contrato fixo e chave.

### F06. Check-in e cancelamento
- Como organizador, quero informar o código de um ingresso e ver a mensagem correta de check-in.
- Como organizador, quero cancelar um evento publicado (irreversível) com estorno/cancelamento dos ingressos.

### F07. Painel do evento
- Como organizador, quero ver na página de gestão confirmados, pendentes, check-ins, vagas, receita e estornados.

## 6. Funcionalidades

Convenções: IDs de ingresso `tkt_…`, de evento `evt_…` (strings). Dinheiro em **centavos** inteiros; interface em `R$ 1.234,56`. Status do ingresso: `pending` "pendente", `confirmed` "confirmado", `declined` "recusado", `cancelled` "cancelado", `refunded` "estornado"; `checkedIn` é um booleano à parte.

### F01. Autenticação e perfis (app `accounts`)
**Consumes:** nada.
**Provides:**
- Modelo de usuário (id, nome, e-mail único, papel `organizer`|`participant`) e sessão — (usado por F02, F03, F04).
- Guardas de acesso `organizer_required` e `participant_required` — (usado por F02, F04, F06).
- Seed idempotente: organizador A, organizador B, participante — (usado por todos para avaliação).
**Capabilities:** cadastro público `/cadastro/` cria **somente** participante (nome ≤ 120, e-mail válido único case-insensitive, senha ≥ 8 caracteres); login `/entrar/` por e-mail+senha; logout `/sair/` (POST); sessão e CSRF do Django; hash de senha do Django. Pós-login: organizador → `/organizador/`; participante → `next` seguro ou `/`.
**Experience:** erros de formulário em português ("Este e-mail já está cadastrado", "E-mail ou senha inválidos", "A senha deve ter ao menos 8 caracteres"). Visitante em área protegida → redireciona para `/entrar/?next=…`; usuário autenticado com papel errado → HTTP 403.
**Error Handling:** e-mail duplicado; senha curta; tentativa de enviar `role=organizer` no cadastro é ignorada; credenciais inválidas não revelam qual campo errou.

### F02. Gestão e publicação de eventos (app `events`)
**Consumes (F01):** usuário organizador e guarda `organizer_required`.
**Provides:**
- Modelo de evento (id público `evt_…`, organizador dono, nome, início, local, lotação, preço em centavos, status `draft|published|cancelled`) — (F03, F04, F05, F06, F07).
- `lock_event(public_id)`: `SELECT … FOR UPDATE` do evento dentro de transação (protocolo R07) — (F03, F06).
- `public_events()`: eventos publicados e não cancelados — (F04, F05).
- Registro de provedor de ocupação (`events.capacity.register_occupancy_provider`) usado para validar R03 — (F03 registra).
- Registro de painéis da página de gestão (`events.registry.register_manage_panel`) — (F06, F07).
- Página de gestão `/organizador/eventos/<id>/` (R04) com checagem de dono — (F06, F07).
**Capabilities:**
- Criar (`/organizador/eventos/novo/`), editar (`…/<id>/editar/`), publicar (POST `…/<id>/publicar/`). Evento nasce `draft` (R02).
- R01: nome e local obrigatórios; lotação inteira ≥ 1; preço (aceita `100,00` e `100.00`) > 0; início no futuro **ao criar e ao editar** (mensagem: "A data de início deve estar no futuro").
- R03: ao editar, lotação < vagas ocupadas (via provedor de ocupação, sob `lock_event`) é rejeitada ("A lotação não pode ser menor que as vagas ocupadas (N)"); aumentar é aceito. Mudança de preço afeta só compras posteriores (o ingresso guarda o preço da compra — F03).
- Evento `cancelled` não pode ser editado nem publicado (HTTP 409 + mensagem; página de gestão não oferece edição).
- R13: lista `/organizador/` mostra só os próprios eventos; evento de outro organizador em qualquer rota de gestão → **404** sem dados; participante → 403; visitante → login.
**Experience:** lista com nome, data, status e link de gestão; página de gestão mostra dados, ações (editar/publicar) e os painéis registrados, na ordem de registro.
**Error Handling:** validação com mensagens por campo; rejeições não alteram o evento; operações sob lock com rollback.

### F03. Núcleo de compras e pagamentos (app `tickets`)
**Consumes:** F01 (usuário comprador opcional); F02 (evento, `lock_event`, status, provedor de ocupação).
**Provides:**
- `purchase_ticket(event_public_id, buyer_email, card_number, buyer_user=None, channel)` — serviço único de compra; erros `InvalidPurchase`, `EventNotAvailable`, `SoldOut` — (F04, F05).
- Modelos `Ticket` (id `tkt_…`, evento, código único, status, `price_cents` do momento da compra, canal `web|api`, comprador opcional, e-mail do comprador, `checked_in`) e `PaymentJob` — (F04, F05, F06, F07).
- Consultas: `occupied_seats`, `available_seats` (R05), `tickets_of_user`, `get_ticket`, `get_ticket_by_code`, `event_stats` (contagens por estado, receita) — (F02 via provedor, F04, F05, F06, F07).
- Rótulos e valores de status — (F04, F05, F07).
- `cancel_event_tickets(event)`: confirmados→`refunded`, pendentes→`cancelled`, preservando `checked_in`; exige lock do evento já mantido — (F06).
**Capabilities:**
- Compra (R06): cartão de **16 dígitos numéricos**, senão `InvalidPurchase` antes de criar o ingresso. Sob `lock_event`: evento publicado e não cancelado, senão `EventNotAvailable`; ocupadas = pendentes+confirmados relidas após o lock; sem vaga → `SoldOut` (R07); cria o ingresso `pending` (preço = preço do evento naquele momento) e o `PaymentJob` na **mesma transação**. Nenhum lock é mantido durante o gateway.
- Código do ingresso: 8 caracteres `A-Z2-9` sem ambíguos, restrição `UNIQUE` no banco, retry em colisão.
- Gateway simulado (modo `default`, único no fluxo final): final `0001` aprova, `0002` recusa, `0003` aprova lento, `0004` recusa lento, qualquer outro recusa. O atraso é sorteado **no momento da compra** e persistido em `due_at`: rápido ∈ [2 s, 4 s] (resposta dentro de 2–5 s mesmo com polling de 0,5 s); lento ∈ [30 s, 40 s]. O número do cartão **não é armazenado nem logado**; guarda-se só o resultado simulado. `GATEWAY_MODE=fast` (apenas testes automatizados) encurta os atrasos.
- Worker (`manage.py run_worker`, polling 0,5 s): para cada `PaymentJob` vencido, em transação curta: trava o evento e depois o ingresso (ordem evento→ingresso), relê; só se evento não cancelado **e** ingresso ainda `pending` aplica `confirmed` (aprovado) ou `declined` (recusado → libera vaga); caso contrário descarta o resultado. Marca o job processado (idempotente, persistente: sobrevive a reinício do worker).
- R05: ocupadas = `pending`+`confirmed`; disponíveis = lotação − ocupadas; 0 se evento cancelado.
**Error Handling:** cartão inválido, evento indisponível, esgotado; cada um sem criar ingresso nem job.

### F04. Vitrine e Meus ingressos (app `storefront`)
**Consumes:** F01 (`participant_required`, usuário); F02 (`public_events`, evento); F03 (`purchase_ticket`, `available_seats`, `tickets_of_user`, rótulos).
**Provides:** páginas `/`, `/eventos/<id>/`, `/meus-ingressos/` — (F07 para verificação do canal web).
**Capabilities:** vitrine pública lista eventos publicados e não cancelados (nome, data, local, preço, vagas). Detalhe com formulário de compra (campo de cartão) para participante logado (e-mail do comprador = e-mail da conta); visitante vê link para entrar. Sem vaga: a vitrine exibe `Ingressos esgotados` no lugar da compra e, se a tentativa ocorrer (página antiga), como resposta (HTTP 409). Cartão inválido: erro "Número do cartão inválido" e nenhum ingresso. Evento indisponível no POST → 404 "Evento indisponível". "Meus ingressos": evento, rótulo do status (pendente/confirmado/recusado/cancelado/estornado) e código de cada ingresso do próprio participante (R09).
**Experience:** após comprar, redireciona para Meus ingressos mostrando `pendente`; recarregar mostra o novo status (sem tempo real).
**Error Handling:** cartão inválido, esgotado, evento indisponível; CSRF.

### F05. API de parceiros (app `partner_api`)
**Consumes:** F02 (`public_events`, evento); F03 (`purchase_ticket`, consultas, status).
**Provides:** rotas `/api/partner/*` — (F07 para verificação do canal API).
**Capabilities (contrato fixo):** todas exigem `X-Api-Key` (chave de demo no README; env `PARTNER_API_KEY`); ausente/inválida → `401 {"error":"unauthorized"}`.
- `GET /api/partner/events` → `200` lista `[{id,name,startsAt (ISO-8601 com offset, ex. 2026-12-05T21:00:00-03:00),priceCents,availableSeats}]` só de publicados/não cancelados.
- `POST /api/partner/events/{eventId}/purchases` corpo `{buyerEmail,cardNumber}` → `202 {ticketId,code,status:"pending"}`. Ordem de erros após a chave: corpo inválido (JSON ruim, campo faltando, e-mail mal formado, cartão ≠ 16 dígitos) `422 {"error":"invalid_request"}` → evento inexistente/rascunho/cancelado `404 {"error":"event_not_available"}` → sem vaga `409 {"error":"sold_out"}`.
- `GET /api/partner/tickets/{ticketId}` → `200 {ticketId,code,eventId,status,checkedIn}` de qualquer canal; inexistente `404 {"error":"ticket_not_found"}`.
Compras pela API não têm conta de participante, mas contam para lotação, painel, check-in e cancelamento.
**Error Handling:** todos os erros em JSON; sem CSRF nas rotas da API.

### F06. Check-in e cancelamento (app `operations`)
**Consumes:** F01 (`organizer_required`); F02 (`lock_event`, painéis de gestão, dono, status); F03 (`Ticket`, `get_ticket_by_code`, `cancel_event_tickets`, status).
**Provides:** painéis "Check-in" e "Cancelar evento" na página de gestão; `checkin(event, code)` e `cancel_event(event)` — (F07 verifica estados resultantes).
**Capabilities:**
- Check-in (POST `/organizador/eventos/<id>/checkin/`): sob `lock_event`, a **primeira** situação verdadeira define a mensagem (R10): (1) código inexistente ou de outro evento → `Ingresso inválido para este evento`; (2) evento cancelado → `Evento cancelado`; (3) ingresso não `confirmed` → `Ingresso não confirmado`; (4) já feito check-in → `Ingresso já utilizado`; (5) senão marca `checked_in` e exibe `Entrada liberada`. Código normalizado (trim, maiúsculas). Check-in simultâneo do mesmo código: exatamente um `Entrada liberada`.
- Cancelamento (POST `…/cancelar/`): só evento `published`; sob `lock_event` define `cancelled` (irreversível) e chama `cancel_event_tickets` **na mesma transação** (confirmados→estornados, pendentes→cancelados, `checked_in` preservado). Respostas tardias do gateway não mudam nada (worker descarta).
- R13: operações em evento de outro organizador → 404.
**Error Handling:** cancelar rascunho ou já cancelado → rejeitado sem efeito; check-in em evento de outro organizador → 404.

### F07. Painel do evento (app `dashboard`)
**Consumes:** F02 (registro de painéis, página de gestão, dono); F03 (`event_stats`, status); F04 e F05 (vendas dos dois canais); F06 (check-in e cancelamento).
**Provides:** painel registrado na página de gestão — (nenhum consumidor).
**Capabilities (R12):** **Confirmados** = ingressos `confirmed` (inclui com check-in); **Pendentes** = `pending`; **Check-ins** = `confirmed` com `checked_in`; **Vagas disponíveis** = R05; **Receita** = soma de `price_cents` dos `confirmed` (preço vigente na compra), formatada `R$ 350,00`; **Estornados** = `refunded`. Vendas de vitrine e API contam igualmente. Cada número em rótulo + valor legíveis (`Confirmados` / `3`).
**Experience:** exibido na página de gestão, atualizado ao recarregar.

## 7. Fora de escopo
- Deploy e qualquer ambiente além do local; gateway de pagamento real, e-mail e notificações.
- App mobile e qualidade visual; atualização em tempo real (recarregar basta).
- Cadastro de organizador pelo produto; mais de um ingresso por compra; mapa de assentos; cancelamento/transferência de ingresso pelo participante.
- Fuso horário avançado (usa-se `America/Sao_Paulo`); Redis/Celery, SPA, microserviços; funcionalidades opcionais não previstas no brief.

## 8. Grafo de dependências

### 8.1 Tabela (ordem topológica)
| # | Feature | Prioridade | Dependências |
|---|---|---|---|
| F01 | Autenticação e perfis | 1 | None |
| F02 | Gestão e publicação de eventos | 1 | F01 |
| F03 | Núcleo de compras e pagamentos | 1 | F01, F02 |
| F04 | Vitrine e Meus ingressos | 1 | F01, F02, F03 |
| F05 | API de parceiros | 1 | F02, F03 |
| F06 | Check-in e cancelamento | 1 | F01, F02, F03 |
| F07 | Painel do evento | 2 | F02, F03, F04, F05, F06 |

### 8.2 Foundation
Base compartilhada (`config/`, `common/`, `scripts/`, Compose) é entregue **antes** das features, no commit de base. F01 (modelo de usuário) e F02 (modelo de evento) sustentam as demais e rodam sequencialmente.

### 8.3 Waves
- **Wave 1**: F01
- **Wave 2**: F02
- **Wave 3**: F03
- **Wave 4**: F04, F05, F06 (paralela: branches/worktrees e ambientes Docker independentes; limite simultâneo inicial 2)
- **Wave 5**: F07

```mermaid
graph TD
  F01[Auth] --> F02[Eventos]
  F01 --> F03[Compras]
  F02 --> F03
  F01 --> F04[Vitrine]
  F02 --> F04
  F03 --> F04
  F02 --> F05[API]
  F03 --> F05
  F02 --> F06[Checkin/Cancel]
  F01 --> F06
  F03 --> F06
  F02 --> F07[Painel]
  F03 --> F07
  F04 --> F07
  F05 --> F07
  F06 --> F07
```

### 8.4 Propriedade de arquivos, rotas e migrations (para a wave paralela)
| Feature | Dono de | Rotas | Migrations |
|---|---|---|---|
| F01 | `src/accounts/**` | `/cadastro/`, `/entrar/`, `/sair/` | `accounts` |
| F02 | `src/events/**` | `/organizador/`, `/organizador/eventos/…` (novo, `<id>/`, `editar`, `publicar`) | `events` |
| F03 | `src/tickets/**` | — (sem rotas públicas) | `tickets` |
| F04 | `src/storefront/**` | `/`, `/eventos/<id>/`, `/eventos/<id>/comprar/`, `/meus-ingressos/` | nenhuma |
| F05 | `src/partner_api/**` | `/api/partner/…` | nenhuma |
| F06 | `src/operations/**` | `/organizador/eventos/<id>/checkin/`, `…/cancelar/` | nenhuma (usa campos já existentes) |
| F07 | `src/dashboard/**` | — (painel via registro) | nenhuma |

Pontos de extensão estáveis (existentes antes da wave 4): `common.registry` (seed/worker), `events.registry.register_manage_panel`, descoberta automática de apps em `config/settings.py`/`config/urls.py`. Nenhuma feature da wave 4 edita arquivos compartilhados; só README/AGENTS/tracking (integrador). Wave 4 não cria migrations, evitando conflitos de numeração.

## 9. Critérios de aceite

Cada critério tem ID único e é verificado por ao menos um item do contrato da feature (manifesto de cobertura).

### F01
- **F01-AC1** Cadastro público com nome, e-mail e senha válidos cria conta de **participante** autenticada/logável.
- **F01-AC2** Cadastro rejeita e-mail duplicado (case-insensitive), e-mail inválido, senha < 8 e campos vazios, sem criar usuário.
- **F01-AC3** Login com credenciais válidas autentica; inválidas exibem "E-mail ou senha inválidos"; logout (POST) encerra a sessão.
- **F01-AC4** Não existe forma pública de criar organizador: `role=organizer` enviado no cadastro é ignorado.
- **F01-AC5** A seed cria organizador A, organizador B e um participante; executar duas ou mais vezes não duplica nem falha e as credenciais seguem válidas.
- **F01-AC6** `organizer_required`: visitante → redirect para `/entrar/?next=…`; participante → 403; organizador → acesso. `participant_required` análogo (organizador → 403).
- **F01-AC7** Pós-login: organizador vai a `/organizador/`; participante vai a `next` local ou `/`; `next` externo é ignorado.
- **F01-AC8** POSTs de cadastro, login e logout exigem token CSRF.

### F02
- **F02-AC1** (R01, R02) Criar evento válido cria `draft` com id `evt_…` e redireciona para a página de gestão; preço persistido em centavos.
- **F02-AC2** (R01) Rejeita nome/local vazios, lotação < 1 ou não inteira, preço ≤ 0 e início no passado (inclui "ontem"), sem criar evento.
- **F02-AC3** (R01) Editar aplica as mesmas validações, inclusive início no passado.
- **F02-AC4** (R02) Publicar muda `draft`→`published`; republicar um publicado não tem efeito colateral; rascunho nunca é retornado por `public_events()`.
- **F02-AC5** (R11-parte) Evento `cancelled` não pode ser editado nem publicado (409, nada muda; a página de gestão não oferece edição).
- **F02-AC6** (R04) A página de gestão tem URL própria estável `/organizador/eventos/<id>/` e exibe os dados do evento e os painéis registrados em ordem.
- **F02-AC7** (R13) Organizador vê na lista só os próprios eventos; acessar por URL (gestão, editar, publicar) evento de outro → 404 sem dados; participante 403; visitante → login.
- **F02-AC8** (R03) Editar lotação consulta o provedor de ocupação sob `lock_event`: valor < ocupadas rejeitado, ≥ aceito (sem provedor = 0 ocupadas).
- **F02-AC9** `lock_event` executa `SELECT … FOR UPDATE` do evento e é usado por editar/publicar (comprovado por teste que bloqueia a linha).
- **F02-AC10** (R02) `public_events()` retorna apenas `published` e não `cancelled`.

### F03
- **F03-AC1** (R06) Compra cria ingresso `pending` e `PaymentJob` na mesma transação e retorna sem esperar o gateway (< 1 s com cartão `…0003`).
- **F03-AC2** (R09) Ingresso recebe id `tkt_…` e código único de 8 caracteres com `UNIQUE` no banco; `price_cents` = preço do evento na compra.
- **F03-AC3** (R05) `available_seats` = lotação − (pending+confirmed); `declined`, `cancelled` e `refunded` não ocupam; evento cancelado → 0.
- **F03-AC4** (R07) Sem vaga: `SoldOut`, nenhum ingresso criado.
- **F03-AC5** (R07) 30 chamadas concorrentes (threads, PostgreSQL real) em evento de lotação 5 → exatamente 5 sucessos e 25 `SoldOut`, repetido em ≥ 10 rodadas; ocupadas nunca > lotação.
- **F03-AC6** Cartão com ≠ 16 dígitos ou não numérico → `InvalidPurchase` antes de criar ingresso; o número do cartão não aparece em nenhuma tabela nem log.
- **F03-AC7** Evento inexistente/rascunho/cancelado → `EventNotAvailable` sem efeitos.
- **F03-AC8** Gateway no modo `default`: `0001` aprovado e `0002`/outros recusados com atraso ∈ [2 s, 4 s]; `0003` aprovado e `0004` recusado com atraso ∈ [30 s, 40 s] (amostragem ≥ 500).
- **F03-AC9** (R08) Com worker rodando, `0001` fica `confirmed` em ≤ 5 s; `0002` fica `declined` em ≤ 5 s e a vaga volta.
- **F03-AC10** (R08) Resultado do worker é idempotente e persistente: reinício do worker não perde nem repete; job processado não é reaplicado.
- **F03-AC11** (R11) Job vencido de ingresso não pendente (ou de evento cancelado) é descartado sem alterar o status.
- **F03-AC12** `cancel_event_tickets`: `confirmed`→`refunded`, `pending`→`cancelled`, `checked_in` preservado, outros status intactos.
- **F03-AC13** (R03) Mudar o preço do evento não altera `price_cents` de ingressos já criados.
- **F03-AC14** Valores/rótulos de status: `pending/pendente`, `confirmed/confirmado`, `declined/recusado`, `cancelled/cancelado`, `refunded/estornado`.

### F04
- **F04-AC1** (R02) `/` lista (sem login) apenas eventos publicados e não cancelados com nome, data, local, preço e vagas.
- **F04-AC2** (R07) Evento sem vaga mostra `Ingressos esgotados` no lugar da compra; tentativa de compra em evento esgotado responde 409 com `Ingressos esgotados`.
- **F04-AC3** (R06) Participante logado compra pelo detalhe; a compra nasce pendente e aparece em Meus ingressos como `pendente`; com `…0001` vira `confirmado` em ≤ 5 s ao recarregar.
- **F04-AC4** (R05, R08) Compra pendente ocupa vaga; cartão recusado resulta em `recusado` e a vaga é liberada na vitrine.
- **F04-AC5** (R09) Meus ingressos mostra evento, rótulo do status e código de cada ingresso do próprio participante, e nenhum de outros.
- **F04-AC6** Cartão inválido → "Número do cartão inválido", sem ingresso; evento indisponível → 404 "Evento indisponível".
- **F04-AC7** Visitante não compra (vai ao login); organizador não compra nem acessa Meus ingressos (403); CSRF obrigatório.

### F05
- **F05-AC1** Sem `X-Api-Key` ou com chave errada, as três rotas → `401 {"error":"unauthorized"}`.
- **F05-AC2** `GET /api/partner/events` retorna só publicados/não cancelados, com `id`, `name`, `startsAt` (ISO com offset), `priceCents` (inteiro), `availableSeats` (R05).
- **F05-AC3** `POST …/purchases` válido → `202 {ticketId, code, status:"pending"}` (IDs string); a compra ocupa vaga imediatamente.
- **F05-AC4** Ordem de erros: `422 invalid_request` (corpo inválido, inclusive evento inexistente com corpo inválido) → `404 event_not_available` (inexistente/rascunho/cancelado) → `409 sold_out`.
- **F05-AC5** `GET …/tickets/{id}` → `200 {ticketId, code, eventId, status, checkedIn}` de qualquer canal; inexistente → `404 ticket_not_found`.
- **F05-AC6** (R07) Duas rodadas, cada uma em evento novo com lotação 5, de 30 compras HTTP simultâneas → exatamente 5×`202` e 25×`409` (teste automatizado contra PostgreSQL real e fluxo manual via `curl`/`xargs`).
- **F05-AC7** Compras pela API não têm conta de participante (comprador nulo) e usam o mesmo serviço da vitrine.

### F06
- **F06-AC1** (R10) Mensagens exatas na ordem de precedência: inexistente/outro evento → `Ingresso inválido para este evento`; evento cancelado → `Evento cancelado`; não confirmado → `Ingresso não confirmado`; já usado → `Ingresso já utilizado`; senão `Entrada liberada` e `checkedIn=true`.
- **F06-AC2** (R10) Check-in simultâneo do mesmo código resulta em exatamente uma `Entrada liberada` e uma `Ingresso já utilizado`.
- **F06-AC3** (R11) Cancelar um evento `published` o torna `cancelled` irreversível (sem reabrir, editar nem republicar); cancelar rascunho ou já cancelado é rejeitado sem efeito.
- **F06-AC4** (R11) No cancelamento, confirmados → `refunded`, pendentes → `cancelled` (≤ 10 s; implementação síncrona), `checkedIn` preservado.
- **F06-AC5** (R11) Resposta do gateway posterior ao cancelamento não altera nenhum ingresso (ex.: pendente `…0003` cancelado antes de 30 s continua `cancelled` após 45 s).
- **F06-AC6** (R13) Check-in e cancelamento em evento de outro organizador → 404 sem efeito; participante/visitante sem acesso.
- **F06-AC7** (R07/R11) Compras simultâneas ao cancelamento: nenhum ingresso fica `pending`/`confirmed` num evento cancelado.

### F07
- **F07-AC1** (R12) O painel na página de gestão mostra Confirmados, Pendentes, Check-ins, Vagas disponíveis, Receita (`R$ 0,00` formatada) e Estornados iguais à contagem direta dos ingressos.
- **F07-AC2** (R03, R12) Receita soma o preço vigente em cada compra: 2 compras a R$ 100 + 1 a R$ 150 → `R$ 350,00`; recusados/estornados/cancelados/pendentes não somam.
- **F07-AC3** (R12) Cenário de cancelamento: Confirmados 0, Pendentes 0, Check-ins 0, Vagas 0, Receita `R$ 0,00`, Estornados 1.
- **F07-AC4** (R13) O painel só aparece para o dono; outro organizador não vê números nem nome.

### Critérios cross-feature (um ou mais por aresta do grafo)
| ID | Aresta | Critério |
|---|---|---|
| **X-F01-F02-1** | F01→F02 | Organizador A da seed cria evento e é o dono; participante e visitante são barrados em `/organizador/…` pelas guardas de F01. |
| **X-F01-F03-1** | F01→F03 | Compra com `buyer_user` de F01 grava o comprador; compra de canal API grava comprador nulo e ambos usam o mesmo serviço. |
| **X-F01-F04-1** | F01→F04 | Participante criado pelo cadastro de F01 compra na vitrine e vê só os seus ingressos; visitante é levado ao login; organizador recebe 403. |
| **X-F01-F06-1** | F01→F06 | Participante e visitante são barrados por `organizer_required` no check-in e no cancelamento (participante 403; visitante → `/entrar/?next=…`); o organizador dono acessa; o mesmo comportamento vale via HTTP e pela interface. |
| **X-F02-F03-1** | F02→F03 | (R03) Com ingressos `pending`/`confirmed` ocupando N vagas, reduzir a lotação abaixo de N é rejeitado, igual a N é aceito, aumentar é aceito; `declined`/`cancelled`/`refunded` não contam. |
| **X-F02-F03-2** | F02→F03 | (R02) Só evento publicado e não cancelado aceita compra; rascunho/cancelado → `EventNotAvailable`. |
| **X-F02-F03-3** | F02→F03 | (R03) Mudar o preço no evento vale só para compras posteriores. |
| **X-F02-F03-4** | F02→F03 | (R07/R03) Compras concorrentes com edição de lotação mantêm ocupadas ≤ lotação final (ambos sob `lock_event`). |
| **X-F02-F04-1** | F02→F04 | Rascunho fora da vitrine; publicar faz aparecer; evento com status `cancelled` sai da vitrine; edições de nome/preço aparecem. |
| **X-F03-F04-1** | F03→F04 | A compra da vitrine usa o serviço de F03 (canal `web`): ocupa vaga, rótulos de status de F03 em Meus ingressos, recusa libera vaga na vitrine, esgotado exibe `Ingressos esgotados`. |
| **X-F02-F05-1** | F02→F05 | A listagem da API reflete `public_events()` (rascunho e cancelado ausentes) com `priceCents` e `startsAt` do evento. |
| **X-F03-F05-1** | F03→F05 | Compra pela API passa por `purchase_ticket`; `availableSeats` cai e volta conforme o worker; 30 compras simultâneas → 5×`202` e 25×`409` (duas rodadas). |
| **X-F03-F05-2** | F03→F05 | `GET /tickets/{id}` reflete as transições do worker (`pending`→`confirmed`/`declined`) e consulta ingresso comprado pela vitrine. |
| **X-F02-F06-1** | F02→F06 | Os painéis de check-in e cancelamento aparecem na página de gestão de F02 para o dono; evento de outro organizador → 404; após cancelar, F02 rejeita editar/publicar. |
| **X-F03-F06-1** | F03→F06 | Cancelar converte confirmados em `refunded` e pendentes em `cancelled`; resposta tardia do gateway (cartão `…0003`) não altera nenhum após 45 s. |
| **X-F03-F06-2** | F03→F06 | Check-in só libera ingresso `confirmed`; ingresso `pending` → `Ingresso não confirmado`; `refunded` em evento cancelado → `Evento cancelado`. |
| **X-F03-F06-3** | F03→F06 | Compras concorrentes ao cancelamento: nenhum ingresso `pending`/`confirmed` sobra após o cancelamento; check-in duplicado concorrente libera uma vez. |
| **X-F02-F07-1** | F02→F07 | O painel é renderizado dentro da página de gestão de F02 pelo registro de painéis, só para o dono (outro organizador → 404). |
| **X-F03-F07-1** | F03→F07 | Cada número do painel é igual à contagem direta dos ingressos e à regra R05/R12; receita usa `price_cents` do ingresso (preço 100→150 resulta `R$ 350,00` no cenário de 3 confirmados). |
| **X-F04-F07-1** | F04→F07 | Ingresso comprado na vitrine por participante é contado no painel (Pendentes → Confirmados). |
| **X-F05-F07-1** | F05→F07 | Ingresso comprado pela API é contado no painel e na lotação. |
| **X-F06-F07-1** | F06→F07 | Check-in aumenta Check-ins sem reduzir Confirmados; cancelamento resulta em Confirmados 0, Pendentes 0, Check-ins 0, Vagas 0, Receita `R$ 0,00`, Estornados 1. |
| **X-F06-F07-2** | F06→F07 | (R11 integrado) Evento cancelado some da vitrine (F04) e da API (F05), compra pela API → `404 event_not_available`, edição bloqueada. |

### Rastreabilidade das regras
| Regra | Critérios |
|---|---|
| R01 | F02-AC1, F02-AC2, F02-AC3 |
| R02 | F02-AC1, F02-AC4, F02-AC10, F04-AC1, F05-AC2, X-F02-F03-2, X-F02-F04-1, X-F02-F05-1 |
| R03 | F02-AC8, F03-AC13, X-F02-F03-1, X-F02-F03-3, X-F02-F03-4, F07-AC2 |
| R04 | F02-AC6 |
| R05 | F03-AC3, F04-AC4, F05-AC2 |
| R06 | F03-AC1, F04-AC3, F05-AC3 |
| R07 | F03-AC4, F03-AC5, F04-AC2, F05-AC6, X-F03-F05-1, F06-AC7 |
| R08 | F03-AC9, F03-AC10, F04-AC4 |
| R09 | F03-AC2, F04-AC5 |
| R10 | F06-AC1, F06-AC2, X-F03-F06-2 |
| R11 | F02-AC5, F03-AC11, F03-AC12, F06-AC3, F06-AC4, F06-AC5, X-F03-F06-1, X-F06-F07-2 |
| R12 | F07-AC1, F07-AC2, F07-AC3, X-F03-F07-1, X-F06-F07-1 |
| R13 | F02-AC7, F06-AC6, F07-AC4, X-F01-F06-1, X-F02-F06-1, X-F02-F07-1 |

## 10. Decisões técnicas e premissas
- **Stack**: Django 5.2 LTS + Python 3.13, PostgreSQL 17, worker Python (`manage.py run_worker`), gunicorn (4 processos × 8 threads), Docker Compose. Monólito modular na mesma origem (UI e API). Justificativa: sessões/CSRF/hash/ORM/migrations/`select_for_update` nativos, sem Redis/Celery.
- **R07 (concorrência)**: transação `READ COMMITTED` (padrão do PostgreSQL) + `SELECT … FOR UPDATE` na linha do **evento** antes de reler ocupação/preço/estado. Em READ COMMITTED, o `FOR UPDATE` bloqueia até a transação concorrente terminar e as consultas seguintes veem os dados já confirmados (cada comando tem snapshot novo), logo duas compras do mesmo evento são serializadas. Todas as operações que alteram ocupação/estado (compra, edição, publicação, cancelamento, worker, check-in) seguem a ordem evento→ingresso com transações curtas. Referência: documentação oficial do PostgreSQL 17, "Explicit Locking — Row-Level Locks" e "Transaction Isolation — Read Committed".
- **Gateway assíncrono**: o resultado é decidido na compra e persistido em `PaymentJob.due_at`; o worker consulta jobs vencidos a cada 0,5 s. Compra nunca espera o gateway.
- **Cancelamento síncrono**: ingressos atualizados na mesma transação do cancelamento (≤ 10 s por construção); o worker descarta resultados de ingressos não pendentes.
- **Premissas**: 404 para evento de outro organizador (não revela existência); código de ingresso case-insensitive na entrada; e-mail de compra pela vitrine = e-mail da conta; chave de parceiro de demonstração `catraca-demo-partner-key` (não é segredo real).
- **Independência da avaliação**: cada avaliação roda em subagente/sessão nova sem o histórico do implementador, recebendo apenas feature, SHA, contrato e instruções de ambiente (ver `docs/harness/PROCESSO.md`).
