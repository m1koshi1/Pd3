from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import EmulatedAccount, GizmoCredit


def get_balance(user) -> Decimal:
    account = EmulatedAccount.objects.filter(user=user).first()
    return account.balance if account else Decimal(0)


@transaction.atomic
def credit_payment(payment) -> GizmoCredit:
    """
    Зачисляет сумму платежа на баланс клиента. Повторный вызов для того же
    платежа ничего не зачисляет - запись GizmoCredit уникальна по платежу.
    """
    credit, created = GizmoCredit.objects.select_for_update().get_or_create(
        payment=payment, defaults={'operation_key': f'eg-pay-{payment.pk}-{payment.provider_id[-12:]}'})
    if credit.status == GizmoCredit.DONE:
        return credit
    credit.attempts += 1
    credit.last_attempt_at = timezone.now()
    account, _ = EmulatedAccount.objects.select_for_update().get_or_create(user=payment.user)
    account.balance += payment.amount
    account.updated_at = timezone.now()
    account.save()
    credit.status = GizmoCredit.DONE
    credit.save()
    return credit
