"""Служебный интерфейс (рисунки 27–29)."""
from datetime import timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Role, User
from bookings.grouping import group_bookings
from bookings.models import Booking
from bookings.services import run_regulations
from club.models import Seat, Setting
from club.services import hall_zones

from . import services
from .decorators import role_required
from .models import Fault

ADMIN = Role.ADMIN


@role_required(ADMIN)
def shift(request):
    """Брони текущей смены (рисунок 28): время, место, клиент, статус и кнопки «Пришёл» / «Неявка»."""
    run_regulations()
    start, end, name = services.current_shift()
    # Плюс ближайшие 2 часа, чтобы в конце смены были видны клиенты, которые скоро придут.
    end = max(end, timezone.now() + timedelta(hours=2))
    items = (Booking.objects.filter(start__lt=end, end__gt=start)
             .exclude(status__in=[Booking.PENDING, Booking.CANCELLED])
             .select_related('seat__room__zone', 'kind', 'client', 'marked_by'))
    groups = group_bookings(items)
    now = timezone.now()
    for g in groups:
        g['client'] = g['first'].client
        g['started'] = g['start'] <= now
        g['marked_by'] = g['first'].marked_by
    return render(request, 'staff/shift.html', {
        'groups': groups, 'shift_name': name, 'now': now,
        'hold': Setting.get_int('hold_minutes'), 'no_show': Setting.get_int('no_show_minutes'),
    })


@role_required(ADMIN)
@require_POST
def booking_action(request, group):
    action = request.POST.get('action')
    try:
        if action == 'arrived':
            services.mark_arrived(request.user, group)
            messages.success(request, 'Приход отмечен, оплаченное время зачислено на баланс клиента в Gizmo')
        elif action == 'no_show':
            services.mark_no_show(request.user, group)
            messages.info(request, 'Отмечена неявка, место освобождено')
        elif action == 'cancel':
            services.cancel_by_club(request.user, group, request.POST.get('reason') or 'неисправность места')
            messages.info(request, 'Бронь отменена, клиенту оформлен полный возврат')
    except services.StaffError as e:
        messages.error(request, str(e))
    return redirect(request.POST.get('next') or 'staff:shift')


@role_required(ADMIN)
@require_POST
def client_adult(request, user_id):
    client = get_object_or_404(User, pk=user_id)
    services.set_adult(request.user, client, request.POST.get('adult') == '1')
    messages.success(request, f'{client.name}: совершеннолетие {"подтверждено" if client.is_adult else "снято"}')
    return redirect('staff:shift')


@role_required(ADMIN)
def hall(request):
    """Схема зала для персонала (рисунок 29): статусы мест, обслуживание, журнал неисправностей."""
    run_regulations()
    selected = None
    upcoming = []
    if request.GET.get('seat'):
        selected = get_object_or_404(Seat.objects.select_related('room__zone'), number=request.GET['seat'])
        upcoming = group_bookings(Booking.objects.filter(seat=selected, status__in=Booking.HOLDING, end__gt=timezone.now())
                                  .select_related('seat__room__zone', 'kind', 'client'))
    return render(request, 'staff/hall.html', {
        'zones': hall_zones(), 'selected': selected, 'upcoming': upcoming,
        'faults': Fault.objects.select_related('seat', 'found_by', 'fixed_by')[:30],
    })


@role_required(ADMIN)
@require_POST
def seat_maintenance(request, number):
    seat = get_object_or_404(Seat, number=number)
    on = request.POST.get('on') == '1'
    description = request.POST.get('description', '').strip()
    if on and not description:
        messages.error(request, 'Опишите неисправность')
    else:
        services.set_maintenance(request.user, seat, on, description)
        messages.success(request, f'Место {seat.number}: {"на обслуживании" if on else "снова в работе"}')
    return redirect(f"{reverse('staff:hall')}?seat={seat.number}")
