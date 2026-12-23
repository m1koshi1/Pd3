"""
Демо-учётные записи для проверки ролей. Только для разработки!
Запуск: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand

from accounts.models import Role, User

PASSWORD = 'easygame2026'
USERS = [
    ('+79000000001', 'Максим', Role.CLIENT, False),
    ('+79000000002', 'Ольга', Role.ADMIN, False),
    ('+79000000003', 'Анна', Role.SENIOR, False),
    ('+79000000004', 'Павел', Role.MANAGER, True),
]


class Command(BaseCommand):
    help = 'Создаёт демо-пользователей: клиент, администратор, старший администратор, управляющий'

    def handle(self, *args, **options):
        for phone, name, role, superuser in USERS:
            user, created = User.objects.get_or_create(phone=phone, defaults={'name': name, 'role': Role.objects.get(name=role)})
            user.role = Role.objects.get(name=role)
            user.is_staff = user.is_superuser = superuser
            user.is_adult = role != Role.CLIENT
            user.set_password(PASSWORD)
            user.save()
            self.stdout.write(f'{"создан" if created else "обновлён"}: {phone} — {name} ({user.role})')
        self.stdout.write(self.style.SUCCESS(f'Пароль у всех: {PASSWORD}'))
