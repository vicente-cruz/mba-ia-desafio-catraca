# Catraca — MVP de venda de ingressos

Django + PostgreSQL + worker Python, em Docker Compose. Monólito modular, UI HTML e API de parceiros na mesma origem. Construído em modo agente (PRD → spec/plano/contrato → implementação → avaliação independente → integração).

## Pré-requisitos
Linux/WSL com Docker (Compose v2) e `curl`. Nada mais: runtimes Python ficam em containers. Playwright (UI) roda em container via `scripts/browser.sh`.

## Comandos (a partir da raiz)
| Ação | Comando |
|---|---|
| Subir (build, migrations, seed idempotente, readiness real) | `./scripts/up.sh` |
| Derrubar (`--clean` apaga também o volume do banco) | `./scripts/down.sh [--clean]` |
| Gates (ruff, `manage.py check`, migrations em dia, pytest em PostgreSQL real) | `./scripts/gates.sh [args do pytest]` |
| Navegador (screenshots/UI) | `./scripts/browser.sh script.mjs` |

Para um banco virgem (por exemplo, antes de rodar o fluxo de avaliação em uma máquina que já subiu o projeto), use `./scripts/down.sh --clean` antes de `./scripts/up.sh`; sem `--clean` o volume do banco é reaproveitado.

`./scripts/up.sh` imprime `WEB=… API=…` (por padrão `http://localhost:8000`; `WEB` e `API` são o mesmo endereço). Em worktrees git, projeto Compose e porta são derivados do caminho (`scripts/env.sh`), então ambientes não colidem. Há proxy HTTP em algumas máquinas: use `curl --noproxy '*'` para `localhost`.

## Credenciais da seed
| Papel | E-mail | Senha |
|---|---|---|
| Organizador A | `organizador.a@catraca.test` | `Catraca@123` |
| Organizador B | `organizador.b@catraca.test` | `Catraca@123` |
| Participante | `participante@catraca.test` | `Catraca@123` |

Chave de parceiro de demonstração (não é segredo real; configurável por `PARTNER_API_KEY`): `catraca-demo-partner-key`, enviada no cabeçalho `X-Api-Key` em `/api/partner/…`. Cadastro público cria somente participantes.

## Decisões de stack
- **Django/Python + templates, PostgreSQL, worker Python.** Sem Redis/Celery, SPA ou serviços pagos. Sessões, CSRF e hash de senha do framework.
- **R07 (sem overbooking):** toda operação que lê ou altera ocupação, preço ou estado de um evento faz `Event.objects.select_for_update()` do evento **antes** de tocar ingressos, dentro de `transaction.atomic()` (READ COMMITTED), relendo os dados depois do lock. Ordem de locks: evento → ingresso. O lock nunca é mantido durante a espera do gateway. Como compra, edição, publicação, cancelamento, worker e check-in serializam no mesmo lock do evento, a contagem de vagas lida sob o lock é exata e a venda acima da lotação é impossível. Testado em PostgreSQL real com HTTP concorrente (30 compras simultâneas em evento de lotação 5 → 5×202 e 25×409).
- **Um único serviço de compra:** `tickets.services.purchase_ticket` atende vitrine e API.
- **Gateway simulado:** modo `default` é o único usado no fluxo final e responde pelo final do cartão de 16 dígitos: `0001` aprova em 2–5 s, `0002` recusa em 2–5 s, `0003` aprova em 30–40 s, `0004` recusa em 30–40 s. `GATEWAY_MODE=fast` existe só para testes automatizados. Número de cartão não é armazenado nem logado.
- **Worker:** processa pagamentos vencidos de forma idempotente e persistente, aplicando o resultado sob transação só se o evento não foi cancelado e o ingresso ainda está `pending`.
- **Extensões:** apps de feature em `src/<app>/` são descobertos por `config/settings.py` e `config/urls.py`; `common.registry` (seed, jobs) e `events.registry` (painéis da gestão).

## Mapa dos artefatos
| O quê | Onde |
|---|---|
| PRD (features, Provides/Consumes, DAG, waves, ACs e cross-ACs, fora de escopo) | `docs/PRD.md` |
| Estado do projeto | `docs/prd_progress.json` |
| Spec, plano e contrato por feature | `docs/Fxx-nome/{spec.md,plan.md,contract.md}` |
| Relatórios de avaliação (imutáveis, um por rodada) | `docs/Fxx-nome/eval-report-<UTC>.md` (+ `eval-screenshots-*`) |
| Protocolo implementar → avaliar → corrigir; prompt do avaliador | `docs/harness/PROCESSO.md`, `docs/harness/prompt-avaliador.md` |
| Instruções para agentes | `AGENTS.md` (canônico), `CLAUDE.md` (aponta para ele) |
| Scripts e infraestrutura | `scripts/`, `docker-compose.yml`, `Dockerfile` |
| Código | `src/` (`accounts`, `events`, `tickets`, `storefront`, `partner_api`, `operations`, `dashboard`, `common`, `config`) |

Features: F01 autenticação e perfis · F02 gestão e publicação de eventos · F03 núcleo de compras e pagamentos · F04 vitrine e Meus ingressos · F05 API de parceiros · F06 check-in e cancelamento · F07 painel do evento.

## Avaliação independente
Cada feature foi avaliada por um subagente novo, sem o histórico do implementador, que recebeu só a identidade da feature, o SHA e o contrato, e escreveu um relatório novo por rodada (commit logo após a geração, nunca editado). O relatório mais recente de cada feature é PASS. Ver `docs/prd_progress.json` para o último relatório de cada uma.

- **F01:** três rodadas (a primeira reprovou 1 item e bloqueou outro; as seguintes aprovaram).
- **F07:** quatro rodadas. As duas primeiras (SHAs `960ff55` e `4c29fe6`) reprovaram somente o item `F07-HTTP-02` porque o roteiro do `given` no contrato era inexequível (com a lotação cheia, a compra T3/T4 recebia 409); o código estava correto e produzia R$ 350,00 na ordem do enunciado. O roteiro foi corrigido (duas vezes) sem alterar o resultado esperado.
- **Saneamento após auditoria externa (SHA `59d525b`):** a auditoria apontou contratos que cobriam só parte de critérios (F04: preço editado na vitrine; F05: compra pela UI e tempo por rajada) e a dependência F01→F06 não registrada. Os contratos de todas as features foram completados (menores adições, sem alterar critérios do PRD) e o PRD ganhou `F01 → F06` e `X-F01-F06-1`. Todas as features foram reavaliadas por avaliadores novos em SHA integrado, com relatórios novos (os anteriores permanecem): F04 e F06 em `6fa5856`; F01, F02, F03, F05 e F07 em `f7a8312` (diferença para `6fa5856`: só quatro contratos, comandos `pytest` reescritos como `./scripts/gates.sh <caminho relativo a src/>`). A reavaliação da F05 em `6fa5856` reprovou (relatório preservado) porque o comando de concorrência do contrato, com prefixo `src/`, não executava; a rodada seguinte aprovou.

## Paralelismo e PRs
F01–F03 foram integradas por merge local (waves 1–3, sem paralelismo). A wave 4 (F04, F05, F06) foi desenvolvida em worktrees e ambientes Docker isolados e integrada por PRs: [#1 F04](https://github.com/vicente-cruz/mba-ia-desafio-catraca/pull/1), [#2 F05](https://github.com/vicente-cruz/mba-ia-desafio-catraca/pull/2), [#3 F06](https://github.com/vicente-cruz/mba-ia-desafio-catraca/pull/3); a F07 (wave 5) foi integrada pelo [#4](https://github.com/vicente-cruz/mba-ia-desafio-catraca/pull/4).

Evidência temporal da wave 4 (horários -03:00 dos commits de cada PR, `git log <base>..<branch>`):

| PR | Primeiro commit | Último commit (inclui relatório) | Último commit de implementação |
|---|---|---|---|
| #1 F04 | 16:41:38 | 16:50:08 | 16:44:40 |
| #2 F05 | 16:41:24 | 16:53:33 | 16:46:17 |
| #3 F06 | 16:46:40 | 16:57:48 | 16:48:36 |

Contando todos os commits de cada PR, o primeiro de cada um é estritamente anterior ao último dos outros dois. Contando só commits de implementação, F04 e F05 sobrepõem, mas o primeiro commit da F06 (16:46:40) é posterior ao último de implementação de F04 (16:44:40) e de F05 (16:46:17): a F06 só começou quando uma vaga do limite simultâneo (2) se liberou. Nenhum timestamp foi manipulado nem commit artificial criado.

Limitação: as branches só foram publicadas depois da avaliação; os PRs #1–#3 foram abertos e mesclados em sequência (merge commit, sem squash), então as janelas de PR aberto no GitHub não se sobrepõem, embora o trabalho nas branches tenha sido simultâneo.

## Limitações conhecidas
- `partner_api/tests/test_concurrency.py::test_http_burst_exactly_capacity` (30 threads contra o `live_server` de teste) falhou 2 vezes em suítes completas rodadas enquanto outros containers disputavam a máquina; não foi reproduzido em 4 rodadas completas seguidas numa máquina ociosa nem isoladamente, e a causa não foi capturada (hipótese: sensibilidade a carga do servidor de teste, não overbooking; a mesma carga contra o Compose real deu 5×202/25×409 em todas as rodadas).
- `source scripts/env.sh` em zsh resolve a raiz errada (usa `BASH_SOURCE`); os scripts `up/down/gates` não são afetados (use `bash -c` para carregá-lo manualmente).
- Os horários escritos no cabeçalho de alguns relatórios de avaliação (F01 rodada 1, F04, F06) são os que o avaliador declarou e podem ser posteriores ao commit que os criou; como relatórios são imutáveis, não foram alterados. O horário confiável é o do commit (`git log`). Os horários de `docs/prd_progress.json` são derivados dos commits de merge.

## Validação final
Fluxo do avaliador (passos 1–18) executado por um validador independente em clone limpo da `main` publicada, com Docker, modo padrão e atrasos reais do gateway:
- Rodada 1, SHA `5806315`: todos PASS (`docs/final-validation/`).
- Rodada 2, após o saneamento da auditoria externa, SHA `217b072`: todos PASS, gates exit 0 com 167 testes e cinco rajadas de 30 compras (todas 5×202/25×409, cinco confirmados em até 4,44 s) (`docs/final-validation/rodada-2/`). Desde `59d525b` só mudaram `docs/` e `README.md`; a entrega final altera ainda apenas um comentário de `scripts/browser.sh` e este README.
