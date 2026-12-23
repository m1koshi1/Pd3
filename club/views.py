"""Публичные страницы клуба."""
from django.shortcuts import get_object_or_404, render

from .info import CLUB
from .models import Seat, Zone
from .services import hall_zones, price_rows


def home(request):
    """Главная страница (рисунок 16)."""
    from bookings.services import seat_statuses

    statuses = seat_statuses()
    free = sum(1 for st in statuses.values() if st == 'free')
    return render(request, 'club/home.html', {'club': CLUB, 'free': free, 'total': len(statuses)})


def contacts(request):
    """Карта и контакты (рисунок 26)."""
    return render(request, 'club/contacts.html', {'club': CLUB, 'map_query': f"{CLUB['city']}, {CLUB['address']}"})


def hall(request):
    """Схема зала (рисунок 18): места по зонам и комнатам, цвет — статус места."""
    return render(request, 'club/hall.html', {'zones': hall_zones()})


def seat_detail(request, number):
    """Карточка места (рисунок 19): зона, характеристики ПК и цены."""
    seat = get_object_or_404(Seat.objects.select_related('room__zone', 'config'), number=number)
    return render(request, 'club/seat.html', {
        'seat': seat, 'zone': seat.zone, 'prices': price_rows(seat.zone),
        'page_title': f'Место {seat.number}', 'page_subtitle': f'Зона {seat.zone.name} · комната {seat.room.number}',
    })


def prices(request):
    """Тарифы и оборудование по зонам (таблица 2)."""
    zones = [{'zone': z, 'rows': price_rows(z), 'config': z.rooms.first().seats.first().config} for z in Zone.objects.all()]
    return render(request, 'club/prices.html', {'zones': zones})


def privacy(request):
    """Политика обработки персональных данных (152-ФЗ)."""
    return render(request, 'club/privacy.html', {'club': CLUB})
