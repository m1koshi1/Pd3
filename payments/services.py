"""Операции с платежами: создание, подтверждение оплаты, отмена, возврат."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from notifications.services import notify

from . import yookassa
from .models import Payment, Refund


def create_payment(user, purpose: str, amount: Decimal) -> Payment:
    return Payment.objects.create(user=user, purpose=purpose, amount=amount, provider_id=yookassa.new_provider_id())


@transaction.atomic
def mark_paid(payment: Payment) -> Payment:
    """
    Платёжный сервис сообщил об успешной оплате. Операция идемпотентна:
    повторное уведомление о том же платеже ничего не меняет.
    """
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != Payment.CREATED:
        return payment
    payment.status = Payment.PAID
    payment.paid_at = timezone.now()
    payment.receipt_url = yookassa.receipt_url(payment)
    payment.save(update_fields=['status', 'paid_at', 'receipt_url'])

    if payment.purpose == Payment.BOOKING:
        from bookings.services import activate_paid_booking
        activate_paid_booking(payment)
    return payment


def cancel_payment(payment: Payment):
    if payment.status == Payment.CREATED:
        payment.status = Payment.CANCELLED
        payment.save(update_fields=['status'])


@transaction.atomic
def refund(payment: Payment, amount: Decimal, reason: str, employee=None) -> Refund | None:
    """Возврат по платежу. Сумма всех возвратов не может превышать сумму платежа."""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if amount <= 0 or payment.status not in (Payment.PAID, Payment.PART_REFUNDED):
        return None
    already = payment.refunded_total
    amount = min(Decimal(amount), payment.amount - already)
    if amount <= 0:
        return None
    # В эмуляции деньги «возвращаются» сразу; с ЮKassa статус «Выполнен» придёт уведомлением.
    r = Refund.objects.create(payment=payment, amount=amount, reason=reason, employee=employee, status=Refund.DONE)
    payment.status = Payment.REFUNDED if already + amount >= payment.amount else Payment.PART_REFUNDED
    payment.save(update_fields=['status'])
    notify(payment.user, f'Возврат {amount:.0f} ₽ оформлен: {reason}. Деньги вернутся на карту в течение нескольких дней.')
    return r
