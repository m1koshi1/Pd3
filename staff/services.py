"""Действия персонала: отметка прихода и неявки, отмена брони клубом, обслуживание мест."""
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from bookings.models import Booking
from gizmo.client import credit_payment
from notifications.services import notify
from payments.models import Payment
from payments.services import refund

from .models import Fault, log_change


class StaffError(Exception):
    pass


def current_shift(now: datetime | None = None) -> tuple[datetime, datetime, str]:
    """Смены клуба: дневная 10:00–22:00 и ночная 22:00–10:00."""
    now = timezone.localtime(now or timezone.now())
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if 10 <= now.hour < 22:
        return day + timedelta(hours=10), day + timedelta(hours=22), 'Дневная смена 10:00–22:00'
    start = day + timedelta(hours=22) if now.hour >= 22 else day - timedelta(hours=2)
    return start, start + timedelta(hours=12), 'Ночная смена 22:00–10:00'


def _group(group, statuses):
    items = list(Booking.objects.select_for_update(of=('self',)).filter(group=group, status__in=statuses).select_related('payment', 'client'))
    if not items:
        raise StaffError('Бронь не найдена или её статус уже изменён')
    return items


@transaction.atomic
def mark_arrived(employee, group):
    """
    Клиент пришёл (функция 13): бронь → «Клиент пришёл», оплаченная сумма зачисляется
    на баланс клиента в Gizmo — с него Gizmo списывает игровое время.
    """
    items = _group(group, [Booking.ACTIVE])
    now = timezone.now()
    Booking.objects.filter(id__in=[b.id for b in items]).update(status=Booking.ARRIVED, marked_by=employee, marked_at=now)
    payment = items[0].payment
    if payment and payment.status == Payment.PAID:
        credit_payment(payment)
    log_change(employee, items[0], 'status', Booking.ACTIVE, Booking.ARRIVED)
    return items


@transaction.atomic
def mark_no_show(employee, group):
    """Клиент не пришёл: бронь → «Неявка», место освобождается."""
    items = _group(group, [Booking.ACTIVE])
    if items[0].start > timezone.now():
        raise StaffError('Неявку можно отметить только после начала брони')
    Booking.objects.filter(id__in=[b.id for b in items]).update(status=Booking.NO_SHOW, marked_by=employee, marked_at=timezone.now())
    log_change(employee, items[0], 'status', Booking.ACTIVE, Booking.NO_SHOW)
    return items


@transaction.atomic
def cancel_by_club(employee, group, reason: str):
    """Отмена брони клубом (функция 15), например из-за неисправности, — с полным возвратом."""
    items = _group(group, [Booking.PENDING, Booking.ACTIVE])
    Booking.objects.filter(id__in=[b.id for b in items]).update(status=Booking.CANCELLED)
    payment = items[0].payment
    if payment and payment.status == Payment.PAID:
        refund(payment, payment.amount, reason, employee=employee)
    notify(items[0].client, f'Клуб отменил вашу бронь: {reason}. Деньги возвращены полностью.', sms=True)
    log_change(employee, items[0], 'status', items[0].status, Booking.CANCELLED)
    return items


@transaction.atomic
def set_maintenance(employee, seat, on: bool, description: str = ''):
    """Перевод места на обслуживание и обратно с записью в журнал неисправностей (функция 27)."""
    if seat.under_maintenance == on:
        return
    if on:
        Fault.objects.create(seat=seat, description=description or 'Без описания', found_by=employee)
    else:
        Fault.objects.filter(seat=seat, fixed_at__isnull=True).update(fixed_at=timezone.now(), fixed_by=employee)
    log_change(employee, seat, 'under_maintenance', seat.under_maintenance, on)
    seat.under_maintenance = on
    seat.save(update_fields=['under_maintenance'])


def set_adult(employee, client, adult: bool):
    """Совершеннолетие клиента отмечает администратор при первом посещении."""
    if client.is_adult != adult:
        log_change(employee, client, 'is_adult', client.is_adult, adult)
        client.is_adult = adult
        client.save(update_fields=['is_adult'])
