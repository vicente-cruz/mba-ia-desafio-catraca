# Spec — F01 Autenticação e perfis

Requisitos: `docs/PRD.md` §6 F01 e ACs F01-AC1..8. Sem dependências.

## Decisões técnicas
- App `src/accounts/`. Modelo `accounts.User(AbstractUser)`: remove `username` como credencial; `USERNAME_FIELD = "email"`, e-mail único (índice único em `lower(email)` via `UniqueConstraint(Lower("email"))`), campo `name` (≤120), `role` com choices `organizer|participant` (default `participant`). `first_name/last_name/username` mantidos pelo AbstractUser mas não usados (username = e-mail para compat). `settings.AUTH_USER_MODEL` já é definido condicionalmente em `config/settings.py` quando o app existe — a migration `0001` do app é a inicial do projeto.
- Login case-insensitive sem backend extra (`config/settings.py` não é editado por features): `UserManager.get_by_natural_key` usa `email__iexact`, e `normalize_email` grava em minúsculas; a view chama `authenticate(request, username=<email>, password=…)` (o `ModelBackend` usa `USERNAME_FIELD`).
- Views (FBV com forms Django): `GET/POST /cadastro/` (campos `name`, `email`, `password`), `GET/POST /entrar/` (`email`, `password`, `next`), `POST /sair/`. Após cadastro, o usuário já fica autenticado e é redirecionado como no login. Template base: `common/base.html` (já tem links de entrar/sair).
- `accounts/permissions.py`: decoradores `organizer_required` e `participant_required` — não autenticado → `redirect_to_login(next)` (302 para `/entrar/?next=`); autenticado sem o papel → `PermissionDenied` (403). Expor também `role_home(user)`.
- `next` seguro: `url_has_allowed_host_and_scheme(next, allowed_hosts={request.get_host()})`.
- Seed: `accounts/seed.py` registrada em `AppConfig.ready()` via `common.registry.register_seeder("accounts", seed_users)`; usa `get_or_create` por e-mail e **não** reseta senha em reexecução (define senha só ao criar). Credenciais: `organizador.a@catraca.test` / `Catraca@123` (nome "Organizador A"), `organizador.b@catraca.test` / `Catraca@123`, `participante@catraca.test` / `Catraca@123`.
- CSRF: padrão do Django (middleware ativo); templates usam `{% csrf_token %}`.
- Mensagens: "Este e-mail já está cadastrado", "E-mail ou senha inválidos", "A senha deve ter ao menos 8 caracteres", "Informe um e-mail válido", "Informe o seu nome".

## Testes (pytest, PostgreSQL real)
Cobrir F01-AC1..AC8: cadastro válido/inválido, duplicidade case-insensitive, role ignorado, login/logout, seed duas vezes, guardas (3 papéis × 2 decoradores), `next` externo ignorado, CSRF (`Client(enforce_csrf_checks=True)` → 403).

## Extensões que outras features usarão
`organizer_required`, `participant_required`, `User.role`, seed (e-mails acima).
