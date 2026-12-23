"""
Расчётные алгоритмы бронирования. Номер в комментарии — номер формулы в курсовом проекте.
"""
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from club.models import Tariff, TariffKind, Zone

STEP = timedelta(minutes=30)


def is_weekend(dt: datetime) -> bool:
    """Выходные — суббота и воскресенье (по местному времени клуба)."""
    return timezone.localtime(dt).weekday() >= 5


def day_type(dt: datetime) -> str:
    return Tariff.WEEKEND if is_weekend(dt) else Tariff.WEEKDAY


def interval(start: datetime, kind: TariffKind, hours: int = 1) -> tuple[datetime, datetime]:
    """
    Начало и окончание брони, формула (6): t_к = t_н + d.
    Пакет «Ночь» начинается и заканчивается в фиксированное время: 22:00 – 8:00.
    """
    if kind.is_night:
        local = timezone.localtime(start)
        start = local.replace(hour=22, minute=0, second=0, microsecond=0)
        return start, start + timedelta(minutes=kind.duration_min)
    minutes = kind.duration_min * hours if kind.is_hourly else kind.duration_min
    return start, start + timedelta(minutes=minutes)


def overlaps(s1: datetime, e1: datetime, s2: datetime, e2: datetime) -> bool:
    """Пересечение двух броней, формула (1). В базе то же проверяет ограничение исключения."""
    return s1 < e2 and s2 < e1


def money(value) -> Decimal:
    return Decimal(value).quantize(Decimal('1'), rounding=ROUND_HALF_UP)


def seat_price(zone: Zone, kind: TariffKind, start: datetime, end: datetime) -> Decimal:
    """
    Стоимость брони одного места.
    Почасовая оплата — формула (2): C = Σ cᵢ·Δtᵢ, интервал делится на части по границам суток,
    потому что в будни и выходные цена разная. Пакеты — цена из прайс-листа на день начала.
    """
    prices = {(t.kind_id, t.day_type): t.price for t in Tariff.objects.filter(zone=zone, kind=kind)}
    if not kind.is_hourly:
        return money(prices[(kind.id, day_type(start))])
    total = Decimal(0)
    t = start
    while t < end:
        local = timezone.localtime(t)
        next_midnight = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        part_end = min(next_midnight, end)
        hours = Decimal((part_end - t).total_seconds()) / 3600
        total += prices[(kind.id, day_type(t))] * hours
        t = part_end
    return money(total)


def team_price(prices: list[Decimal]) -> Decimal:
    """Стоимость командной брони, формула (7): C_к = Σ C_j."""
    return sum(prices, Decimal(0))


def refund_amount(price: Decimal, start: datetime, cancel_at: datetime, free_hours: float, late_share: float) -> Decimal:
    """
    Сумма возврата при отмене брони клиентом, формула (10):
    B = C, если до начала осталось не меньше Δ_в часов; иначе B = k_в · C.
    """
    if start - cancel_at >= timedelta(hours=free_hours):
        return money(price)
    return money(price * Decimal(str(late_share)))
