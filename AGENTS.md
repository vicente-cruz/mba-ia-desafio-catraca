# AGENTS.md — Catraca (porta de entrada dos agentes)

MVP de venda de ingressos (Django + PostgreSQL + worker, Docker Compose). Fonte de requisitos: `docs/PRD.md` (regras R01–R13 e API de parceiros).

## Comandos (a partir da raiz do repositório)
| Ação | Comando |
|---|---|
| Subir tudo (build, migrations, seed, readiness) | `./scripts/up.sh` |
| Derrubar (`--clean` apaga também o volume do banco) | `./scripts/down.sh [--clean]` |
| Gates (ruff, `manage.py check`, migrations em dia, pytest em PostgreSQL real) | `./scripts/gates.sh [args do pytest]` |
| Navegador (Playwright em container, para UI/screenshots) | `./scripts/browser.sh script.mjs` — o script usa `import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright')`; `$CATRACA_WEB` tem a URL; salvar screenshots sob o repositório (montado em `/work`) |
| Comando Django | `docker compose run --rm --no-deps --entrypoint "" -w /app/src web python manage.py <cmd>` (após `source scripts/env.sh`) |

Isolamento por worktree: `scripts/env.sh` deriva `COMPOSE_PROJECT_NAME` e `CATRACA_WEB_PORT` do caminho quando o diretório é um worktree git (main: projeto `catraca`, porta 8000). Pode-se fixar em `.env.local` (ignorado). O banco não publica porta. `WEB` e `API` são o mesmo endereço (`http://localhost:$CATRACA_WEB_PORT`).
Nesta máquina há proxy HTTP no ambiente: use `curl --noproxy '*'` para `localhost`.

## Regras do projeto
- Nunca enfraquecer testes/contratos para acomodar código. Mensagens literais (R07/R10, status) e contratos HTTP são fixos.
- Gateway: modo `default` (2–5 s / 30–40 s) é o único usado no fluxo final. `GATEWAY_MODE=fast` existe só para testes automatizados.
- **Protocolo de concorrência (R07):** toda operação que lê/altera ocupação, preço ou estado de um evento faz `Event.objects.select_for_update()` do evento ANTES de tocar ingressos, dentro de `transaction.atomic()`, relendo dados após o lock. Nunca segurar o lock durante espera externa. Ordem de locks: evento → ingresso.
- Um único serviço de compra (`tickets.services.purchase_ticket`) atende vitrine e API.
- Não armazenar nem logar número de cartão.
- Apps de feature ficam em `src/<app>/` e são descobertos por `config/settings.py` (`FEATURE_APPS`) e `config/urls.py` (`<app>/urls.py`). Não editar esses arquivos para registrar features. Extensões: `common.registry` (seed, jobs do worker) e `events.registry` (painéis da página de gestão).
- Cada feature só edita os arquivos do seu app (propriedade em `docs/PRD.md` §8.4) e as suas migrations.
- Tracking: `docs/prd_progress.json` é atualizado apenas pelo integrador (agente coordenador).
- Avaliador: sessão/subagente novo, sem contexto do implementador; não altera código, spec, plano nem contrato; gera relatório novo e único por rodada (`docs/Fxx-*/eval-report-<UTC>.md`), que nunca é editado depois do commit.

## Mapa dos artefatos
- `docs/PRD.md` — PRD (features, Provides/Consumes, DAG, waves, ACs, ACs cross-feature, fora de escopo)
- `docs/prd_progress.json` — estado do projeto (status e último relatório por feature)
- `docs/Fxx-nome/{spec.md,plan.md,contract.md,eval-report-*.md}` — por feature
- `docs/harness/PROCESSO.md` — protocolo de implementação/avaliação/correção
- `scripts/` — up, down, gates, env, entrypoint · `docker-compose.yml`, `Dockerfile`
- `src/` — código (`config/`, `common/`, apps de feature)
