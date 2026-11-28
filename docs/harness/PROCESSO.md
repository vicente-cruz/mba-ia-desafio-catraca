# Processo: implementar → avaliar → corrigir

Instruções próprias do projeto (as skills do curso usadas como referência ficam apenas locais e ignoradas pelo Git).

## Papéis
- **Coordenador/integrador** (sessão principal): mantém `docs/prd_progress.json`, cria branches/worktrees, dispara sessões, integra merges, roda o fluxo final. Não implementa nem avalia como prova.
- **Implementador** (subagente novo por feature): lê `docs/PRD.md`, `AGENTS.md` e `docs/Fxx-*/{spec,plan,contract}.md`; implementa na branch `feature/Fxx-nome`; commits por fase do plano; roda `./scripts/gates.sh`; **não** escreve relatórios de avaliação.
- **Avaliador** (subagente novo, sem histórico nem fork do implementador): recebe só a identidade da feature, o SHA, o caminho do contrato e instruções de ambiente. Executa **todos** os itens do contrato (HTTP, UI, comandos), não altera código/testes/spec/plano/contrato, e grava `docs/Fxx-*/eval-report-<UTC>.md`.
- **Corretor** (subagente novo): recebe o relatório reprovado e os itens falhos, corrige o código, commita; nova avaliação reexecuta o contrato **inteiro**.

## Ciclo
1. Implementador conclui → commit do código (SHA S1).
2. Avaliador em `S1` (worktree/checkout limpo na branch) sobe o ambiente isolado (`./scripts/up.sh`), executa todos os itens e escreve o relatório com data, SHA exato testado (`git rev-parse HEAD` antes de avaliar), ferramenta e modelo reais, veredito PASS/FAIL/BLOCKED por item e evidência (status HTTP, saída de comando, screenshot). O coordenador commita o relatório logo depois (um commit por relatório, nunca reescrito).
3. Se houver FAIL/BLOCKED → corretor → novo SHA → novo avaliador, novo relatório com nome distinto (timestamp UTC). Máximo 3 tentativas por bloqueio; depois registrar e interromper só os dependentes.
4. O relatório mais recente deve aprovar tudo. Só então a feature é `done` no tracking, após integração.
5. O relatório atesta a feature **no SHA avaliado**; regressões entre features são pegas pelo fluxo final na `main`.

## Formato do relatório
Cabeçalho: feature, data UTC, **SHA avaliado**, branch, ferramenta, modelo (declarado pela sessão; se não verificável, escrever "não verificável" — nunca inventar), status geral. Depois: pré-flight, gates, manifesto de cobertura (AC → itens), cada item com `PASS|FAIL|BLOCKED`, o comando/ação e a evidência observada.

## Paralelismo
Worktrees em `.worktrees/<feature>` (ignorado), um ambiente Docker por worktree (`scripts/env.sh` isola projeto e porta). Features da wave paralela iniciam da mesma base, em sessões distintas e simultâneas, com commits substanciais ao longo da execução (sem manipular timestamps).
