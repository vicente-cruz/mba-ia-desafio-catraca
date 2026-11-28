from django.apps import AppConfig


class TicketsConfig(AppConfig):
    name = "tickets"

    def ready(self):
        from common.registry import register_worker_job
        from events.capacity import register_occupancy_provider

        from .services import occupied_seats, process_due_payments

        register_occupancy_provider(occupied_seats)
        register_worker_job("payments", process_due_payments)
