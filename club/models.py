"""
Зал и тарифы (таблицы 19–24) и настройки клуба (таблица 42).
"""
from datetime import time

from django.db import models


class Zone(models.Model):
    """Зона клуба (таблица 19)."""

    SOLO, DUO, BOOTCAMP = 'Solo', 'Duo', 'Bootcamp'
    name = models.CharField('наименование', max_length=20, choices=[(SOLO, SOLO), (DUO, DUO), (BOOTCAMP, BOOTCAMP)], unique=True)
    seats_per_room = models.PositiveSmallIntegerField('мест в комнате')
    description = models.TextField('описание', blank=True)

    class Meta:
        verbose_name = 'зона'
        verbose_name_plural = 'зоны'
        ordering = ['seats_per_room']

    def __str__(self):
        return self.name


class Room(models.Model):
    """Комната зоны (таблица 20)."""

    zone = models.ForeignKey(Zone, verbose_name='зона', on_delete=models.PROTECT, related_name='rooms')
    number = models.CharField('номер комнаты', max_length=20, unique=True)

    class Meta:
        verbose_name = 'комната'
        verbose_name_plural = 'комнаты'
        ordering = ['zone__seats_per_room', 'number']

    def __str__(self):
        return self.number


class PcConfig(models.Model):
    """Конфигурация игрового компьютера (таблица 21)."""

    cpu = models.CharField('процессор', max_length=100)
    gpu = models.CharField('видеокарта', max_length=100)
    ram_gb = models.PositiveSmallIntegerField('оперативная память, ГБ')
    monitor = models.CharField('монитор', max_length=100)
    peripherals = models.CharField('периферия', max_length=200)
    photo = models.CharField('фото', max_length=255, blank=True)

    class Meta:
        verbose_name = 'конфигурация ПК'
        verbose_name_plural = 'конфигурации ПК'

    def __str__(self):
        return f'{self.cpu} / {self.gpu}'


class Seat(models.Model):
    """Игровое место (таблица 22)."""

    room = models.ForeignKey(Room, verbose_name='комната', on_delete=models.PROTECT, related_name='seats')
    config = models.ForeignKey(PcConfig, verbose_name='конфигурация', on_delete=models.PROTECT)
    number = models.PositiveSmallIntegerField('номер места', unique=True)
    x = models.SmallIntegerField('координата X', default=0)
    y = models.SmallIntegerField('координата Y', default=0)
    gizmo_pc_id = models.PositiveIntegerField('id компьютера в Gizmo', unique=True)
    under_maintenance = models.BooleanField('на обслуживании', default=False)

    class Meta:
        verbose_name = 'место'
        verbose_name_plural = 'места'
        ordering = ['number']

    def __str__(self):
        return f'Место {self.number}'

    @property
    def zone(self):
        return self.room.zone


class TariffKind(models.Model):
    """Вид тарифа: почасовая оплата или пакет (таблица 23)."""

    HOUR, P3, P5, NIGHT = 'hour', 'p3', 'p5', 'night'
    CHOICES = [(HOUR, '1 час'), (P3, '3 часа'), (P5, '5 часов'), (NIGHT, 'Ночь')]

    code = models.CharField('наименование', max_length=10, choices=CHOICES, unique=True)
    duration_min = models.PositiveIntegerField('длительность, мин')
    starts_at = models.TimeField('начало действия', null=True, blank=True)
    ends_at = models.TimeField('окончание действия', null=True, blank=True)

    class Meta:
        verbose_name = 'вид тарифа'
        verbose_name_plural = 'виды тарифов'
        ordering = ['duration_min']

    def __str__(self):
        return self.get_code_display()

    @property
    def is_hourly(self):
        return self.code == self.HOUR

    @property
    def is_night(self):
        return self.code == self.NIGHT

    NIGHT_START = time(22, 0)


class Tariff(models.Model):
    """Цена вида тарифа в зоне для будних или выходных дней (таблица 24)."""

    WEEKDAY, WEEKEND = 'weekday', 'weekend'
    zone = models.ForeignKey(Zone, verbose_name='зона', on_delete=models.CASCADE, related_name='tariffs')
    kind = models.ForeignKey(TariffKind, verbose_name='вид тарифа', on_delete=models.PROTECT)
    day_type = models.CharField('тип дня', max_length=10, choices=[(WEEKDAY, 'Будний'), (WEEKEND, 'Выходной')])
    price = models.DecimalField('цена', max_digits=8, decimal_places=2)

    class Meta:
        verbose_name = 'тариф'
        verbose_name_plural = 'тарифы'
        constraints = [
            models.UniqueConstraint(fields=['zone', 'kind', 'day_type'], name='tariff_unique_zone_kind_day'),
            models.CheckConstraint(condition=models.Q(price__gt=0), name='tariff_price_positive'),
        ]

    def __str__(self):
        return f'{self.zone} · {self.kind} · {self.get_day_type_display()}: {self.price} ₽'


class Setting(models.Model):
    """Настройка клуба: правила бронирования и другие параметры (таблица 42)."""

    key = models.CharField('ключ', max_length=50, primary_key=True)
    value = models.CharField('значение', max_length=200)
    description = models.CharField('описание', max_length=200, blank=True)

    class Meta:
        verbose_name = 'настройка'
        verbose_name_plural = 'настройки'

    def __str__(self):
        return f'{self.key} = {self.value}'

    # Значения по умолчанию из ТЗ (п. 2.4.2).
    DEFAULTS = {
        'hold_minutes': ('10', 'Ожидание оплаты брони, мин (τ_опл)'),
        'no_show_minutes': ('15', 'Ожидание клиента до неявки, мин (τ_ож)'),
        'free_cancel_hours': ('2', 'Срок бесплатной отмены, ч до начала (Δ_в)'),
        'late_refund_share': ('0.5', 'Доля возврата при поздней отмене (k_в)'),
        'max_active_bookings': ('2', 'Активных броней у одного клиента'),
        'days_ahead': ('7', 'На сколько суток вперёд можно бронировать'),
    }

    @classmethod
    def get(cls, key: str) -> str:
        row = cls.objects.filter(key=key).first()
        return row.value if row else cls.DEFAULTS[key][0]

    @classmethod
    def get_int(cls, key: str) -> int:
        return int(cls.get(key))

    @classmethod
    def get_float(cls, key: str) -> float:
        return float(cls.get(key))
