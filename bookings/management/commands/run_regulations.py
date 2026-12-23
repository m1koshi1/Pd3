"""
Регламент бронирования. На сервере запускается по расписанию раз в минуту
(cron / планировщик заданий Windows): python manage.py run_regulations
"""
from django.core.management.base import BaseCommand

from bookings.services import run_regulations


class Command(BaseCommand):
    help = 'Снимает неоплаченные брони и отмечает неявки по правилам бронирования'

    def handle(self, *args, **options):
        result = run_regulations()
        self.stdout.write(', '.join(f'{k}: {v}' for k, v in result.items()))
