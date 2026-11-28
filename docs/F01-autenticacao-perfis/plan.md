# Plano — F01

1. **Modelo e migration**: `src/accounts/{__init__,apps,models,managers,migrations/0001_initial}.py`; `AppConfig.ready()` registra seed. Rodar `makemigrations accounts` no container e commitar.
2. **Guardas**: `permissions.py` + testes.
3. **Views/forms/templates**: cadastro, login, logout, `urls.py`; templates em `src/accounts/templates/accounts/`.
4. **Seed**: `seed.py` + teste de idempotência + verificar `./scripts/up.sh` duas vezes.
5. **Gates**: `./scripts/gates.sh` verde; commit por fase.
