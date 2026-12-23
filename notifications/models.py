"""Уведомления пользователям (таблица 41)."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    SMS, CABINET = 'sms', 'cabinet'
    SENT, DELIVERED, ERROR = 'sent', 'delivered', 'error'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='пользователь', on_delete=models.CASCADE, related_name='notifications')
    channel = models.CharField('канал', max_length=10, choices=[(SMS, 'SMS'), (CABINET, 'Личный кабинет')], default=CABINET)
    text = models.CharField('текст', max_length=500)
    sent_at = models.DateTimeField('дата отправки', default=timezone.now)
    status = models.CharField('статус', max_length=10, choices=[(SENT, 'Отправлено'), (DELIVERED, 'Доставлено'), (ERROR, 'Ошибка')], default=DELIVERED)
    is_read = models.BooleanField('прочитано', default=False)

    class Meta:
        verbose_name = 'уведомление'
        verbose_name_plural = 'уведомления'
        ordering = ['-sent_at']

    def __str__(self):
        return self.text[:60]
