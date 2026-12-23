"""Страница оплаты (эмуляция ЮKassa), чек и история операций."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from bookings.services import cancel_booking
from club.models import Setting

from .models import Payment, Refund
from .services import mark_paid


@login_required
def checkout(request, pk):
    """
    Оплата (рисунок 21). В эмуляции — тестовая страница «ЮKassa», в рабочей системе
    клиент оплачивает на сайте ЮKassa, а сервер получает уведомление об оплате.
    """
    payment = get_object_or_404(Payment, pk=pk, user=request.user)
    bookings = list(payment.bookings.select_related('seat__room__zone', 'kind'))
    if payment.status == Payment.PAID:
        return redirect('payments:receipt', pk=payment.pk)
    if payment.status != Payment.CREATED:
        messages.error(request, 'Платёж отменён: время на оплату истекло или бронь отменена')
        return redirect('accounts:cabinet')
    if request.method == 'POST':
        if request.POST.get('action') == 'cancel':
            if bookings:
                cancel_booking(request.user, bookings[0].group)
            messages.info(request, 'Оплата отменена, бронь снята')
            return redirect('accounts:cabinet')
        mark_paid(payment)
        return redirect('payments:receipt', pk=payment.pk)
    hold = Setting.get_int('hold_minutes')
    deadline = payment.created_at + timezone.timedelta(minutes=hold)
    return render(request, 'payments/checkout.html', {
        'payment': payment, 'bookings': bookings, 'first': bookings[0] if bookings else None,
        'deadline': deadline, 'hold': hold,
    })


@login_required
def receipt(request, pk):
    """Подтверждение оплаты и электронный чек."""
    payment = get_object_or_404(Payment, pk=pk, user=request.user)
    if payment.status == Payment.CREATED:
        raise Http404
    bookings = list(payment.bookings.select_related('seat__room__zone', 'kind'))
    return render(request, 'payments/receipt.html', {
        'payment': payment, 'bookings': bookings, 'first': bookings[0] if bookings else None,
        'no_show': Setting.get_int('no_show_minutes'),
    })


@login_required
def operations(request):
    """История операций клиента: платежи и возвраты."""
    rows = [
        {'at': p.paid_at or p.created_at, 'title': p.get_purpose_display(), 'amount': -p.amount,
         'note': p.get_status_display(), 'link': p.receipt_url}
        for p in Payment.objects.filter(user=request.user).exclude(status__in=[Payment.CREATED, Payment.CANCELLED])
    ] + [
        {'at': r.created_at, 'title': 'Возврат', 'amount': r.amount, 'note': r.reason, 'link': ''}
        for r in Refund.objects.filter(payment__user=request.user)
    ]
    rows.sort(key=lambda r: r['at'], reverse=True)
    return render(request, 'payments/operations.html', {'rows': rows})
