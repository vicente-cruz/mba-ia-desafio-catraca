from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self):
        from common.registry import register_seeder

        from .seed import seed_users

        register_seeder("accounts", seed_users)
