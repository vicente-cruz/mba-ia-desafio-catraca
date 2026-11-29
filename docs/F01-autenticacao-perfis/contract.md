# Contract — F01 Autenticação e perfis

## Prerequisites
- **Runtime services**: `./scripts/up.sh` (web em `$WEB`, db, worker saudáveis). Em worktree, `$WEB` é o impresso por `up.sh`.
- **Persistent state**: seed carregada (organizador A `organizador.a@catraca.test`, organizador B `organizador.b@catraca.test`, participante `participante@catraca.test`, senha `Catraca@123`).
- **External dependencies**: `curl` (usar `--noproxy '*'`), `docker`, Playwright para itens de UI, executado com `./scripts/browser.sh script.mjs` (Chromium em container; ver AGENTS.md).

## Quality gates
- **gates** — `./scripts/gates.sh` — exit 0, pytest passa.

## Coverage Manifest
| AC | Itens |
|---|---|
| F01-AC1 | F01-HTTP-01, F01-UI-01 |
| F01-AC2 | F01-HTTP-02, F01-HTTP-03 |
| F01-AC3 | F01-HTTP-04, F01-HTTP-05 |
| F01-AC4 | F01-HTTP-06 |
| F01-AC5 | F01-CLI-01, F01-HTTP-07 |
| F01-AC6 | F01-SVC-01 |
| F01-AC7 | F01-HTTP-08, F01-HTTP-09 |
| F01-AC8 | F01-HTTP-10 |

## HTTP / CLI / Service / UI
**Verification mode:** curl com cookie jar (`-c/-b`), extraindo `csrfmiddlewaretoken` do HTML do GET; CLI via `docker compose exec -T web …`.

#### `F01-HTTP-01` — cadastro válido
- given: e-mail novo `p1-<rand>@example.com`
- when: GET `/cadastro/`, POST `name=Ana&email=…&password=Senha1234` com CSRF
- then: resposta 302; sessão autenticada (GET `/` com o jar retorna 200 mostrando o e-mail/nome do usuário e botão Sair); no banco (`manage.py shell`) `User.role == "participant"`.

#### `F01-UI-01` — cadastro e login pela interface
- when: no navegador, abrir `/cadastro/`, preencher nome, e-mail novo e senha, enviar; clicar Sair; entrar em `/entrar/` com as mesmas credenciais
- then: após cadastro há indicação do usuário logado; após Sair aparece "Entrar"; após login volta logado (screenshot).

#### `F01-HTTP-02` — duplicidade e e-mail inválido
- when: POST cadastro com o e-mail de F01-HTTP-01 em maiúsculas; POST com `email=invalido`; POST com `name` vazio; POST com `email` vazio; POST com `password` vazia
- then: cada resposta 200 com mensagens "Este e-mail já está cadastrado", "Informe um e-mail válido", "Informe o seu nome", "Informe um e-mail válido", "A senha deve ter ao menos 8 caracteres"; contagem de usuários inalterada após cada POST.

#### `F01-HTTP-03` — senha curta
- when: POST cadastro com senha `abc123`
- then: 200 com "A senha deve ter ao menos 8 caracteres"; usuário não criado.

#### `F01-HTTP-04` — login válido
- when: POST `/entrar/` com `participante@catraca.test`/`Catraca@123` (e com e-mail em caixa diferente)
- then: 302; GET `/` autenticado.

#### `F01-HTTP-05` — login inválido e logout
- when: POST `/entrar/` com senha errada; depois, logado, POST `/sair/`
- then: 200 com "E-mail ou senha inválidos" (mesma mensagem para e-mail inexistente); após `/sair/`, GET `/` com o mesmo jar não mostra o e-mail do usuário e exibe o link "Entrar" (sessão encerrada).

#### `F01-HTTP-06` — sem cadastro de organizador
- when: POST cadastro com campo extra `role=organizer`
- then: usuário criado com `role == "participant"`; e `GET /cadastro/?role=organizer` não oferece papel; nenhuma rota pública cria organizador (inspeção de `config.urls`/formulário).

#### `F01-CLI-01` — seed idempotente
- when: `docker compose exec -T web python manage.py seed` duas vezes, e `./scripts/down.sh && ./scripts/up.sh`
- then: exit 0 sempre; `User.objects.filter(email__in=[3 e-mails]).count() == 3` e roles `organizer, organizer, participant`.

#### `F01-HTTP-07` — credenciais da seed funcionam
- given: estado resultante de F01-CLI-01 (seed executada 2× e `./scripts/down.sh && ./scripts/up.sh` concluído)
- when: nesse estado, login com os três usuários da seed
- then: organizadores → 302 para `/organizador/`; participante → 302 para `/`.

#### `F01-SVC-01` — guardas
- given: view de teste/rota `/organizador/` (se F02 ainda não existe, executar via `./scripts/gates.sh accounts/tests -k permissions`)
- when: visitante, participante, organizador acessam rota decorada com `organizer_required`, e com `participant_required`
- then: visitante 302 `/entrar/?next=…`; papel errado 403; papel certo 200.

#### `F01-HTTP-08` — redirecionamento por papel
- then (ver F01-HTTP-07): organizador vai a `/organizador/`; participante a `/`.

#### `F01-HTTP-09` — `next`
- when: POST `/entrar/?next=/meus-ingressos/` participante; e `next=http://evil.example/`
- then: primeiro 302 → `/meus-ingressos/`; segundo 302 → `/` (host externo ignorado).

#### `F01-HTTP-10` — CSRF
- when: POST em `/cadastro/`, `/entrar/`, `/sair/` sem token
- then: 403 nos três.
