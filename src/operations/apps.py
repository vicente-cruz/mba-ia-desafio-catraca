from django.apps import AppConfig


class OperationsConfig(AppConfig):
    name = "operations"

    def ready(self):
        from events.registry import register_manage_panel

        from .panels import render_cancel_panel, render_checkin_panel

        register_manage_panel("checkin", 20, render_checkin_panel)
        register_manage_panel("cancel", 30, render_cancel_panel)
