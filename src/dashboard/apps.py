from django.apps import AppConfig


class DashboardConfig(AppConfig):
    name = "dashboard"

    def ready(self):
        from events.registry import register_manage_panel

        from .panels import render_dashboard_panel

        register_manage_panel("dashboard", 10, render_dashboard_panel)
