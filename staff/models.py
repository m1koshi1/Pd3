"""Журнал неисправностей мест (таблица 40) и журнал изменений (таблица 43)."""
from django.conf import settings
from django.db import models
from django.utils import timezone

from club.models import Seat


class Fault(models.Model):
    seat = models.ForeignKey(Seat, verbose_name='место', on_delete=models.CASCADE, related_name='faults')
    description = models.CharField('описание', max_length=500)
    found_at = models.DateTimeField('дата обнаружения', default=timezone.now)
    found_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='сотрудник', on_delete=models.PROTECT, related_name='+')
    fixed_at = models.DateTimeField('дата устранения', null=True, blank=True)
    fixed_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='сотрудник устранения', null=True, blank=True,
                                 on_delete=models.PROTECT, related_name='+')

    class Meta:
        verbose_name = 'неисправность'
        verbose_name_plural = 'неисправности'
        ordering = ['-found_at']

    def __str__(self):
        return f'{self.seat}: {self.description[:40]}'


class ChangeLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='кто изменил', on_delete=models.PROTECT)
    at = models.DateTimeField('дата', default=timezone.now)
    object_name = models.CharField('объект', max_length=50)
    record_id = models.BigIntegerField('id записи')
    field = models.CharField('поле', max_length=50)
    old_value = models.CharField('старое значение', max_length=255, blank=True)
    new_value = models.CharField('новое значение', max_length=255, blank=True)

    class Meta:
        verbose_name = 'запись журнала изменений'
        verbose_name_plural = 'журнал изменений'
        ordering = ['-at']

    def __str__(self):
        return f'{self.at:%d.%m %H:%M} {self.user}: {self.object_name}.{self.field}'


def log_change(user, obj, field: str, old, new):
    """Записывает изменение в журнал."""
    return ChangeLog.objects.create(user=user, object_name=obj._meta.db_table, record_id=obj.pk, field=field,
                                    old_value=str(old), new_value=str(new))
