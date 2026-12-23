"""
Обмен с системой управления клубом Gizmo.

GizmoCredit — зачисление денег на баланс клиента в Gizmo (таблица 28): уникальность по платежу
гарантирует, что оплаченная бронь попадёт на баланс ровно один раз, даже при повторной отметке.

EmulatedAccount — эмуляция баланса клиента в Gizmo. Доступа к API Gizmo нет,
поэтому баланс хранится здесь. В рабочей системе таблица не нужна.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class GizmoCredit(models.Model):
    WAITING, DONE, ERROR = 'waiting', 'done', 'error'
    payment = models.OneToOneField('payments.Payment', verbose_name='платёж', on_delete=models.PROTECT, related_name='gizmo_credit')
    operation_key = models.CharField('ключ операции', max_length=64, unique=True)
    status = models.CharField('статус', max_length=10, choices=[(WAITING, 'Ожидает'), (DONE, 'Выполнено'), (ERROR, 'Ошибка')], default=WAITING)
    attempts = models.PositiveSmallIntegerField('число попыток', default=0)
    last_attempt_at = models.DateTimeField('дата последней попытки', null=True, blank=True)

    class Meta:
        verbose_name = 'зачисление в Gizmo'
        verbose_name_plural = 'зачисления в Gizmo'

    def __str__(self):
        return f'{self.payment} → Gizmo: {self.get_status_display()}'


class EmulatedAccount(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, verbose_name='клиент', on_delete=models.CASCADE, related_name='gizmo_account')
    balance = models.DecimalField('баланс, ₽', max_digits=9, decimal_places=2, default=0)
    updated_at = models.DateTimeField('обновлено', default=timezone.now)

    class Meta:
        verbose_name = 'баланс в Gizmo (эмуляция)'
        verbose_name_plural = 'балансы в Gizmo (эмуляция)'
