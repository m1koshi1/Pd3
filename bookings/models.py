"""
Бронь игрового места (таблица 26).

Командная бронь нескольких мест хранится несколькими записями — по одной на место.
Двойную бронь одного места на пересекающееся время запрещает сама база данных:
ограничение исключения PostgreSQL по диапазону [начало, окончание) и номеру места
(брони пересекаются, если каждая начинается раньше, чем заканчивается другая).
"""
from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import Func, Q
from django.utils import timezone

from club.models import Seat, TariffKind


class TsTzRange(Func):
    """SQL-функция tstzrange(начало, окончание, '[)') для ограничения исключения."""

    function = 'TSTZRANGE'
    output_field = DateTimeRangeField()


class Booking(models.Model):
    PENDING = 'pending'
    ACTIVE = 'active'
    ARRIVED = 'arrived'
    DONE = 'done'
    NO_SHOW = 'no_show'
    CANCELLED = 'cancelled'
    STATUSES = [
        (PENDING, 'Ожидает оплаты'),
        (ACTIVE, 'Активна'),
        (ARRIVED, 'Клиент пришёл'),
        (DONE, 'Завершена'),
        (NO_SHOW, 'Неявка'),
        (CANCELLED, 'Отменена'),
    ]
    # Статусы, при которых место занято.
    HOLDING = [PENDING, ACTIVE, ARRIVED]

    client = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='клиент', on_delete=models.PROTECT, related_name='bookings')
    seat = models.ForeignKey(Seat, verbose_name='место', on_delete=models.PROTECT, related_name='bookings')
    kind = models.ForeignKey(TariffKind, verbose_name='вид тарифа', on_delete=models.PROTECT)
    payment = models.ForeignKey('payments.Payment', verbose_name='платёж', null=True, blank=True,
                                on_delete=models.PROTECT, related_name='bookings')
    start = models.DateTimeField('начало')
    end = models.DateTimeField('окончание')
    price = models.DecimalField('стоимость', max_digits=8, decimal_places=2)
    status = models.CharField('статус', max_length=10, choices=STATUSES, default=PENDING)
    created_at = models.DateTimeField('дата создания', default=timezone.now)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='сотрудник', null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name='marked_bookings')
    marked_at = models.DateTimeField('время отметки', null=True, blank=True)
    # Брони одной командной брони связаны общим номером группы.
    group = models.UUIDField('группа (командная бронь)', db_index=True)

    class Meta:
        verbose_name = 'бронь'
        verbose_name_plural = 'брони'
        ordering = ['start']
        constraints = [
            models.CheckConstraint(condition=Q(end__gt=models.F('start')), name='booking_end_after_start'),
            models.CheckConstraint(condition=Q(price__gt=0), name='booking_price_positive'),
            ExclusionConstraint(
                name='booking_no_overlap',
                index_type='GIST',
                expressions=[
                    (TsTzRange('start', 'end', RangeBoundary()), RangeOperators.OVERLAPS),
                    ('seat', RangeOperators.EQUAL),
                ],
                condition=Q(status__in=['pending', 'active', 'arrived']),
            ),
        ]

    def __str__(self):
        return f'{self.seat} · {timezone.localtime(self.start):%d.%m %H:%M} · {self.client.name}'
