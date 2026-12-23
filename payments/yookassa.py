"""
Платёжный сервис ЮKassa.

Сейчас работает эмуляция (YOOKASSA_EMULATION=1): вместо перехода на сайт ЮKassa клиент
попадает на тестовую страницу оплаты внутри приложения, а подтверждение оплаты
приходит не уведомлением (webhook) от ЮKassa, а нажатием кнопки.

Схема та же, что у настоящей ЮKassa:
1) create_payment() создаёт платёж в сервисе и возвращает ссылку для оплаты;
2) клиент оплачивает на странице сервиса;
3) сервис присылает уведомление «payment.succeeded» → services.mark_paid().
Чтобы подключить настоящую ЮKassa, нужно заменить тело create_payment() вызовом её API
и добавить обработчик уведомлений.
"""
import uuid

from django.conf import settings
from django.urls import reverse


def new_provider_id() -> str:
    """Номер операции в платёжном сервисе (у ЮKassa — UUID платежа)."""
    return f'emu-{uuid.uuid4()}'


def confirmation_url(payment) -> str:
    """Куда отправить клиента для оплаты."""
    if settings.YOOKASSA_EMULATION:
        return reverse('payments:checkout', args=[payment.id])
    raise NotImplementedError('Подключение к API ЮKassa не настроено')


def receipt_url(payment) -> str:
    """Ссылка на электронный чек (54-ФЗ). В эмуляции — страница чека в приложении."""
    return reverse('payments:receipt', args=[payment.id])
