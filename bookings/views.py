"""
Страницы и JSON-эндпоинты бронирования.

JSON нужен JavaScript-части страниц: схема зала обновляет статусы каждые 30 секунд,
а форма брони узнаёт занятое время и стоимость без перезагрузки страницы.
"""
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from club.models import Seat, Setting, TariffKind

from .models import Booking
from .pricing import STEP
from payments import yookassa

from .services import BookingError, busy_intervals, cancel_booking, create_booking, quote, run_regulations, seat_statuses


def local_midnight(d: date) -> datetime:
    return timezone.make_aware(datetime.combine(d, datetime.min.time()))


def parse_request(data, room_seats):
    """Достаёт из запроса места, вид тарифа, начало и длительность. Ошибки — ValueError."""
    numbers = {int(n) for n in data.getlist('seats') if n.isdigit()} if hasattr(data, 'getlist') else set()
    if not numbers and data.get('seats'):
        numbers = {int(n) for n in data.get('seats').split(',') if n.strip().isdigit()}
    seats = [s for s in room_seats if s.number in numbers]
    kind = TariffKind.objects.get(code=data.get('kind', 'hour'))
    day = date.fromisoformat(data.get('date'))
    step = int(data.get('step', 0))
    hours = int(data.get('hours', 1))
    if not 0 <= step < 48 or not 1 <= hours <= 12:
        raise ValueError
    return seats, kind, local_midnight(day) + STEP * step, hours


@login_required
def book(request, number):
    """Оформление брони (рисунок 20)."""
    run_regulations()
    seat = get_object_or_404(Seat.objects.select_related('room__zone'), number=number)
    room_seats = list(seat.room.seats.all())
    if request.method == 'POST':
        try:
            seats, kind, start, hours = parse_request(request.POST, room_seats)
            items = create_booking(request.user, seats, kind, start, hours)
        except (ValueError, TariffKind.DoesNotExist):
            messages.error(request, 'Проверьте выбранные параметры брони')
        except BookingError as e:
            messages.error(request, str(e))
        else:
            # Переход к оплате: в эмуляции — страница внутри приложения, с ЮKassa — её сайт.
            return redirect(yookassa.confirmation_url(items[0].payment))
    today = timezone.localdate()
    days = [today + timedelta(days=i) for i in range(Setting.get_int('days_ahead') + 1)]
    kinds = TariffKind.objects.all()
    config = {
        'seat': seat.number,
        'now': timezone.now().isoformat(),
        'days': [{'date': d.isoformat(), 'midnight': local_midnight(d).isoformat(), 'label': date_label(d)} for d in days],
        'kinds': {k.code: {'minutes': k.duration_min, 'name': 'Почасовая оплата' if k.is_hourly else f'Пакет «{k}»'} for k in kinds},
        'urls': {'busy': reverse('bookings:api_busy', args=[seat.number]), 'quote': reverse('bookings:api_quote', args=[seat.number])},
        'submitLabel': SUBMIT_LABEL,
    }
    return render(request, 'bookings/book.html', {
        'seat': seat, 'zone': seat.zone, 'room_seats': room_seats, 'days': days, 'kinds': kinds,
        'subtitle': f'Зона {seat.zone.name} · комната {seat.room.number}',
        'rules': {k: Setting.get(k) for k in Setting.DEFAULTS},
        'late_percent': round(Setting.get_float('late_refund_share') * 100),
        'config': config,
    })


WEEKDAYS = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']
SUBMIT_LABEL = 'Перейти к оплате'


def date_label(d: date) -> str:
    """«пт, 25.12»."""
    return f'{WEEKDAYS[d.weekday()]}, {d:%d.%m}'


@login_required
@require_POST
def cancel(request, group):
    """Отмена брони клиентом из личного кабинета."""
    try:
        amount = cancel_booking(request.user, group)
    except BookingError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f'Бронь отменена. Возврат: {amount:.0f} ₽' if amount else 'Бронь отменена')
    return redirect('accounts:cabinet')


@login_required
def history(request):
    """История броней клиента."""
    items = Booking.objects.filter(client=request.user).select_related('seat__room__zone', 'kind').order_by('-start')
    return render(request, 'bookings/history.html', {'items': items})


# ── JSON ───────────────────────────────────────────────────────────────────

@require_GET
def api_hall(request):
    """Статусы всех мест сейчас — для схемы зала."""
    run_regulations()
    return JsonResponse({'updated': timezone.now().isoformat(), 'seats': seat_statuses()})


@require_GET
def api_busy(request, number):
    """Занятое время мест комнаты за выбранные сутки (с запасом на ночь и длинные брони)."""
    seat = get_object_or_404(Seat, number=number)
    try:
        day = date.fromisoformat(request.GET.get('date', ''))
    except ValueError:
        return HttpResponseBadRequest('date')
    start = local_midnight(day) - timedelta(hours=12)
    end = local_midnight(day) + timedelta(days=2)
    seats = list(seat.room.seats.all())
    return JsonResponse({
        'now': timezone.now().isoformat(),
        'service': [s.number for s in seats if s.under_maintenance],
        'busy': busy_intervals(seats, start, end),
    })


@require_GET
def api_quote(request, number):
    """Интервал и стоимость брони по выбранным параметрам."""
    seat = get_object_or_404(Seat, number=number)
    try:
        seats, kind, start, hours = parse_request(request.GET, list(seat.room.seats.all()))
    except (ValueError, TypeError, TariffKind.DoesNotExist):
        return HttpResponseBadRequest('params')
    if not seats:
        return HttpResponseBadRequest('seats')
    q = quote(seats, kind, start, hours)
    return JsonResponse({'start': q.start.isoformat(), 'end': q.end.isoformat(), 'total': int(q.total),
                         'prices': [int(p) for p in q.prices]})
