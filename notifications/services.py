"""Отправка уведомлений: запись в личный кабинет и, при необходимости, SMS."""
from accounts.sms import send_sms

from .models import Notification


def notify(user, text: str, sms: bool = False) -> Notification:
    if sms:
        ok = send_sms(user.phone, text)
        Notification.objects.create(user=user, channel=Notification.SMS, text=text,
                                    status=Notification.SENT if ok else Notification.ERROR)
    return Notification.objects.create(user=user, channel=Notification.CABINET, text=text)
