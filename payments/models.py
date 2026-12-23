"""Онлайн-платежи и возвраты (таблицы 25 и 27)."""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Payment(models.Model):
    BOOKING, TOPUP, TOURNAMENT = 'booking', 'topup', 'tournament'
    PURPOSES = [(BOOKING, 'Оплата брони'), (TOPUP, 'Пополнение баланса'), (TOURNAMENT, 'Турнирный взнос')]

    CREATED, PAID, CANCELLED, PART_REFUNDED, REFUNDED = 'created', 'paid', 'cancelled', 'part_refunded', 'refunded'
    STATUSES = [(CREATED, 'Создан'), (PAID, 'Оплачен'), (CANCELLED, 'Отменён'),
                (PART_REFUNDED, 'Возвращён частично'), (REFUNDED, 'Возвращён')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='плательщик', on_delete=models.PROTECT, related_name='payments')
    purpose = models.CharField('назначение', max_length=12, choices=PURPOSES)
    amount = models.DecimalField('сумма', max_digits=9, decimal_places=2)
    status = models.CharField('статус', max_length=14, choices=STATUSES, default=CREATED)
    provider_id = models.CharField('номер в платёжном сервисе', max_length=64, unique=True)
    receipt_url = models.CharField('ссылка на чек', max_length=255, blank=True)
    created_at = models.DateTimeField('дата создания', default=timezone.now)
    paid_at = models.DateTimeField('дата оплаты', null=True, blank=True)

    class Meta:
        verbose_name = 'платёж'
        verbose_name_plural = 'платежи'
        ordering = ['-created_at']
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name='payment_amount_positive')]

    def __str__(self):
        return f'{self.get_purpose_display()} · {self.amount} ₽ · {self.get_status_display()}'

    @property
    def refunded_total(self):
        return sum((r.amount for r in self.refunds.all()), 0)


class Refund(models.Model):
    ISSUED, DONE = 'issued', 'done'
    payment = models.ForeignKey(Payment, verbose_name='платёж', on_delete=models.PROTECT, related_name='refunds')
    amount = models.DecimalField('сумма', max_digits=9, decimal_places=2)
    reason = models.CharField('причина', max_length=200)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='сотрудник', null=True, blank=True,
                                 on_delete=models.SET_NULL, help_text='Пусто, если возврат оформлен автоматически')
    created_at = models.DateTimeField('дата', default=timezone.now)
    status = models.CharField('статус', max_length=10, choices=[(ISSUED, 'Оформлен'), (DONE, 'Выполнен')], default=ISSUED)

    class Meta:
        verbose_name = 'возврат'
        verbose_name_plural = 'возвраты'
        ordering = ['-created_at']
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name='refund_amount_positive')]

    def __str__(self):
        return f'Возврат {self.amount} ₽ · {self.reason}'
