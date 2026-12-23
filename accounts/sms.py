"""
Отправка SMS. В ПД3 SMS-шлюз не подключён: при SMS_EMULATION=1 сообщение пишется в консоль
сервера, а код подтверждения показывается на странице. Чтобы подключить шлюз,
достаточно заменить тело send_sms().
"""
import logging
import secrets

from django.conf import settings

log = logging.getLogger('easygame')

CODE_TTL_SECONDS = 5 * 60
MAX_ATTEMPTS = 5


def new_code() -> str:
    """Четырёхзначный код из криптостойкого генератора."""
    return f'{secrets.randbelow(10000):04d}'


def send_sms(phone: str, text: str) -> bool:
    if settings.SMS_EMULATION:
        log.info('SMS на %s: %s', phone, text)
        return True
    raise NotImplementedError('SMS-шлюз не подключён')
