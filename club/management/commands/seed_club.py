"""
Заполняет базу справочными данными клуба: зоны, комнаты, 20 мест, конфигурации ПК,
виды тарифов и цены (таблица 2 курсового проекта), правила бронирования.

Запуск: python manage.py seed_club
Повторный запуск безопасен — существующие записи обновляются, а не дублируются.
"""
from datetime import time
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from club.models import PcConfig, Room, Seat, Setting, Tariff, TariffKind, Zone

ZONES = [
    ('Solo', 1, 'Отдельная комната на одного игрока, самые мощные компьютеры клуба', 'pro', ['S1', 'S2']),
    ('Duo', 2, 'Комната на двоих — играть вместе с другом', 'std', ['D1', 'D2', 'D3', 'D4']),
    ('Bootcamp', 5, 'Комната на команду из пяти человек', 'std', ['B1', 'B2']),
]

CONFIGS = {
    'std': dict(cpu='Intel Core i5-12400F', gpu='NVIDIA GeForce RTX 4060', ram_gb=16, monitor='24″, 165 Гц',
                peripherals='Механическая клавиатура, игровая мышь, гарнитура'),
    'pro': dict(cpu='Intel Core i5-13600KF', gpu='NVIDIA GeForce RTX 4070 Super', ram_gb=32, monitor='24.5″, 240 Гц',
                peripherals='Механическая клавиатура, игровая мышь, гарнитура'),
}

KINDS = [
    ('hour', 60, None, None),
    ('p3', 180, None, None),
    ('p5', 300, None, None),
    ('night', 600, time(22, 0), time(8, 0)),
]

# Таблица 2: цена за одно место, (будни, выходные).
PRICES = {
    'Solo': {'hour': (200, 230), 'p3': (550, 680), 'p5': (870, 1000), 'night': (1000, 1050)},
    'Duo': {'hour': (180, 190), 'p3': (410, 480), 'p5': (580, 760), 'night': (750, 650)},
    'Bootcamp': {'hour': (180, 190), 'p3': (410, 480), 'p5': (580, 650), 'night': (800, 800)},
}


class Command(BaseCommand):
    help = 'Заполняет базу справочными данными клуба (зоны, места, тарифы, правила)'

    @transaction.atomic
    def handle(self, *args, **options):
        configs = {}
        for code, data in CONFIGS.items():
            configs[code], _ = PcConfig.objects.update_or_create(cpu=data['cpu'], gpu=data['gpu'], defaults=data)

        kinds = {}
        for code, minutes, start, end in KINDS:
            kinds[code], _ = TariffKind.objects.update_or_create(
                code=code, defaults={'duration_min': minutes, 'starts_at': start, 'ends_at': end})

        number = 1
        for name, per_room, description, config, rooms in ZONES:
            zone, _ = Zone.objects.update_or_create(name=name, defaults={'seats_per_room': per_room, 'description': description})
            for room_number in rooms:
                room, _ = Room.objects.update_or_create(number=room_number, defaults={'zone': zone})
                for i in range(per_room):
                    Seat.objects.update_or_create(
                        number=number,
                        defaults={'room': room, 'config': configs[config], 'x': i, 'y': rooms.index(room_number),
                                  'gizmo_pc_id': 100 + number})
                    number += 1
            for code, (weekday, weekend) in PRICES[name].items():
                for day_type, price in (('weekday', weekday), ('weekend', weekend)):
                    Tariff.objects.update_or_create(zone=zone, kind=kinds[code], day_type=day_type,
                                                    defaults={'price': Decimal(price)})

        for key, (value, description) in Setting.DEFAULTS.items():
            Setting.objects.get_or_create(key=key, defaults={'value': value, 'description': description})

        self.stdout.write(self.style.SUCCESS(
            f'Готово: зон {Zone.objects.count()}, комнат {Room.objects.count()}, мест {Seat.objects.count()}, '
            f'тарифов {Tariff.objects.count()}'))
