"""
Бизнес-логика бронирования: проверка правил, создание и отмена брони, статусы мест.
Представления (views.py) только вызывают эти функции — так логику проще тестировать.
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from club.models import Seat, Setting, TariffKind

from .models import Booking
from .pricing import STEP, interval, seat_price, team_price


class BookingError(Exception):
    """Нарушено правило бронирования. Текст исключения показывается клиенту."""


@dataclass
class Quote:
    start: datetime
    end: datetime
    prices: list
    total: object


def quote(seats: list[Seat], kind: TariffKind, start: datetime, hours: int) -> Quote:
    """Интервал и стоимость будущей брони без сохранения."""
    s, e = interval(start, kind, hours)
    prices = [seat_price(seat.zone, kind, s, e) for seat in seats]
    return Quote(s, e, prices, team_price(prices))


def check_rules(client, seats: list[Seat], kind: TariffKind, start: datetime, end: datetime, now: datetime | None = None):
    """Правила бронирования. При нарушении — BookingError."""
    now = now or timezone.now()
    if not seats:
        raise BookingError('Выберите место')
    if len({s.room_id for s in seats}) > 1:
        raise BookingError('Командная бронь возможна только в пределах одной комнаты')
    if (timezone.localtime(start).minute % 30) or start.second:
        raise BookingError('Начало брони должно быть кратно 30 минутам')
    if start < now - timedelta(minutes=1):
        raise BookingError('Нельзя забронировать время, которое уже прошло')
    if start > now + timedelta(days=Setting.get_int('days_ahead')):
        raise BookingError(f'Бронировать можно не раньше чем за {Setting.get_int("days_ahead")} суток')
    if kind.is_night and not client.is_adult:
        raise BookingError('Ночная бронь доступна, когда администратор подтвердит ваше совершеннолетие')
    if any(s.under_maintenance for s in seats):
        raise BookingError('Место на техническом обслуживании')
    active = Booking.objects.filter(client=client, status__in=Booking.HOLDING, end__gt=now).values('group').distinct().count()
    if active >= Setting.get_int('max_active_bookings'):
        raise BookingError(f'У вас уже {active} активные брони — это максимум')
    busy = Booking.objects.filter(seat__in=seats, status__in=Booking.HOLDING, start__lt=end, end__gt=start)
    if busy.exists():
        raise BookingError('На это время место уже занято')


def create_booking(client, seats: list[Seat], kind: TariffKind, start: datetime, hours: int) -> list[Booking]:
    """
    Создаёт бронь со статусом «Ожидает оплаты» и платёж к ней — в одной транзакции.
    Место удерживается заданное в настройках число минут; если не оплатить, бронь снимет регламент.
    """
    from payments.models import Payment
    from payments.services import create_payment

    q = quote(seats, kind, start, hours)
    check_rules(client, seats, kind, q.start, q.end)
    group = uuid.uuid4()
    try:
        with transaction.atomic():
            payment = create_payment(client, Payment.BOOKING, q.total)
            return [
                Booking.objects.create(client=client, seat=seat, kind=kind, start=q.start, end=q.end, price=price,
                                       status=Booking.PENDING, group=group, payment=payment)
                for seat, price in zip(seats, q.prices)
            ]
    except IntegrityError:
        # Сработало ограничение исключения: кто-то занял место в ту же секунду.
        raise BookingError('На это время место уже занято')


def activate_paid_booking(payment) -> list[Booking]:
    """Платёж прошёл: бронь становится «Активной», клиент получает подтверждение."""
    from notifications.services import notify

    items = list(Booking.objects.filter(payment=payment, status=Booking.PENDING).select_related('seat'))
    if not items:
        return []
    Booking.objects.filter(id__in=[b.id for b in items]).update(status=Booking.ACTIVE)
    b = items[0]
    seats = ', '.join(str(x.seat.number) for x in items)
    start = timezone.localtime(b.start)
    notify(payment.user, f'Бронь подтверждена: место {seats}, {start:%d.%m} {start:%H:%M}–{timezone.localtime(b.end):%H:%M}.', sms=True)
    return items


def cancellation_refund(items: list[Booking], now: datetime | None = None):
    """Сколько вернём при отмене сейчас."""
    from .pricing import refund_amount

    now = now or timezone.now()
    total = sum((b.price for b in items), 0)
    if items[0].status != Booking.ACTIVE:
        return total * 0
    return refund_amount(total, items[0].start, now, Setting.get_float('free_cancel_hours'), Setting.get_float('late_refund_share'))


@transaction.atomic
def cancel_booking(client, group):
    """Отмена брони клиентом. Неоплаченная — просто снимается, оплаченная — с возвратом по правилам."""
    from payments.services import cancel_payment, refund

    items = list(Booking.objects.select_for_update().filter(client=client, group=group,
                                                             status__in=[Booking.PENDING, Booking.ACTIVE]))
    if not items:
        raise BookingError('Бронь не найдена или уже не может быть отменена')
    amount = cancellation_refund(items)
    Booking.objects.filter(id__in=[b.id for b in items]).update(status=Booking.CANCELLED)
    payment = items[0].payment
    if payment and items[0].status == Booking.PENDING:
        cancel_payment(payment)
    elif payment and amount > 0:
        refund(payment, amount, 'Отмена брони клиентом')
    return amount


def run_regulations(now: datetime | None = None) -> dict:
    """
    Регламент, выполняется при обращении к схеме зала и командой run_regulations:
    - неоплаченные брони снимаются через заданное время после создания;
    - если клиент не пришёл в течение заданного времени после начала — неявка;
    - брони пришедших клиентов после окончания становятся «Завершёнными».
    """
    from payments.models import Payment

    now = now or timezone.now()
    deadline = now - timedelta(minutes=Setting.get_int('hold_minutes'))
    expired = Booking.objects.filter(status=Booking.PENDING, created_at__lt=deadline)
    payment_ids = list(expired.values_list('payment_id', flat=True))
    unpaid = expired.update(status=Booking.CANCELLED)
    Payment.objects.filter(id__in=payment_ids, status=Payment.CREATED).update(status=Payment.CANCELLED)

    no_show_before = now - timedelta(minutes=Setting.get_int('no_show_minutes'))
    no_show = Booking.objects.filter(status=Booking.ACTIVE, start__lt=no_show_before).update(
        status=Booking.NO_SHOW, marked_at=now)
    done = Booking.objects.filter(status=Booking.ARRIVED, end__lte=now).update(status=Booking.DONE)
    return {'unpaid_cancelled': unpaid, 'no_show': no_show, 'done': done}


# ── Схема зала ──────────────────────────────────────────────────────────────

def seat_statuses(now: datetime | None = None) -> dict[int, str]:
    """Статус каждого места сейчас: free / reserved / busy / service."""
    now = now or timezone.now()
    current = {
        b.seat_id: b.status
        for b in Booking.objects.filter(status__in=Booking.HOLDING, start__lte=now, end__gt=now)
    }
    result = {}
    for seat in Seat.objects.all():
        if seat.under_maintenance:
            result[seat.number] = 'service'
        elif current.get(seat.id) == Booking.ARRIVED:
            result[seat.number] = 'busy'
        elif seat.id in current:
            result[seat.number] = 'reserved'
        else:
            result[seat.number] = 'free'
    return result


def busy_intervals(seats: list[Seat], day_start: datetime, day_end: datetime) -> list[dict]:
    """Занятые интервалы мест за период — без данных клиентов, только время."""
    qs = Booking.objects.filter(seat__in=seats, status__in=Booking.HOLDING, start__lt=day_end, end__gt=day_start)
    return [{'seat': b.seat.number, 'start': b.start.isoformat(), 'end': b.end.isoformat()} for b in qs.select_related('seat')]


def day_slots(day_start: datetime) -> list[datetime]:
    """48 вариантов начала брони за сутки с шагом 30 минут."""
    return [day_start + STEP * i for i in range(48)]
