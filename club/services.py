"""Вспомогательные выборки по залу и тарифам."""
from .models import Tariff, TariffKind, Zone


def price_rows(zone: Zone):
    """Строки прайс-листа зоны: вид тарифа, цена в будни, цена в выходные (таблица 2)."""
    prices = {(t.kind_id, t.day_type): t.price for t in Tariff.objects.filter(zone=zone)}
    return [
        {'kind': kind, 'weekday': prices.get((kind.id, 'weekday')), 'weekend': prices.get((kind.id, 'weekend'))}
        for kind in TariffKind.objects.all()
    ]


def hall_zones():
    """Зоны с комнатами и местами для схемы зала — одним набором запросов."""
    return Zone.objects.prefetch_related('rooms__seats')
