"""Общая подготовка данных для тестов: справочники клуба и пользователи."""
from datetime import datetime, timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import Role, User
from club.models import Seat, TariffKind


class ClubTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_club', stdout=StringIO())
        cls.client_user = User.objects.create_user('+79001112233', 'pass-Strong-123', name='Клиент', is_adult=True)
        cls.admin_user = User.objects.create_user('+79001112244', 'pass-Strong-123', role=Role.ADMIN, name='Админ')
        cls.hour = TariffKind.objects.get(code='hour')
        cls.p3 = TariffKind.objects.get(code='p3')
        cls.night = TariffKind.objects.get(code='night')

    @staticmethod
    def seat(n):
        return Seat.objects.select_related('room__zone').get(number=n)

    @staticmethod
    def at(days: int, hour: int, minute: int = 0) -> datetime:
        """Местное время клуба: через `days` суток в hour:minute."""
        d = timezone.localtime() + timedelta(days=days)
        return d.replace(hour=hour, minute=minute, second=0, microsecond=0)

    @classmethod
    def next_weekday(cls, weekday: int, hour: int) -> datetime:
        """Ближайший день недели (0 — понедельник) в будущем, не дальше 7 суток."""
        for days in range(1, 8):
            dt = cls.at(days, hour)
            if dt.weekday() == weekday:
                return dt
        raise AssertionError
