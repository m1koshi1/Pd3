"""
Роли и пользователи (таблицы 17–18 курсового проекта).

Вход выполняется по номеру телефона и паролю, поэтому вместо стандартного
username используется поле phone. Пароль хранится только в виде хеша (Django делает это сам).
"""
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class Role(models.Model):
    """Роль пользователя (таблица 17). Каждая следующая роль имеет права предыдущей."""

    CLIENT = 'client'
    ADMIN = 'admin'
    SENIOR = 'senior'
    MANAGER = 'manager'
    CHOICES = [
        (CLIENT, 'Клиент'),
        (ADMIN, 'Администратор'),
        (SENIOR, 'Старший администратор'),
        (MANAGER, 'Управляющий'),
    ]
    LEVEL = {CLIENT: 0, ADMIN: 1, SENIOR: 2, MANAGER: 3}

    name = models.CharField('наименование', max_length=20, choices=CHOICES, unique=True)

    class Meta:
        verbose_name = 'роль'
        verbose_name_plural = 'роли'

    def __str__(self):
        return self.get_name_display()


phone_validator = RegexValidator(r'^\+7\d{10}$', 'Номер телефона в формате +7XXXXXXXXXX')


def normalize_phone(raw: str) -> str:
    """Приводит номер к виду +7XXXXXXXXXX: «8 (900) 000-00-01» → «+79000000001»."""
    digits = ''.join(ch for ch in raw if ch.isdigit())
    if len(digits) == 11 and digits[0] in '78':
        digits = digits[1:]
    return '+7' + digits if len(digits) == 10 else raw.strip()


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, password=None, role=Role.CLIENT, **extra):
        user = self.model(phone=normalize_phone(phone), role=Role.objects.get(name=role), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra):
        extra.setdefault('name', 'Управляющий')
        extra.update(is_staff=True, is_superuser=True)
        return self.create_user(phone, password, role=Role.MANAGER, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Учётная запись клиента или сотрудника (таблица 18)."""

    ACTIVE = 'active'
    BLOCKED = 'blocked'
    DELETED = 'deleted'
    STATUSES = [(ACTIVE, 'Активен'), (BLOCKED, 'Заблокирован'), (DELETED, 'Удалён')]

    role = models.ForeignKey(Role, verbose_name='роль', on_delete=models.PROTECT, related_name='users')
    phone = models.CharField('номер телефона', max_length=12, unique=True, validators=[phone_validator])
    name = models.CharField('имя', max_length=50)
    is_adult = models.BooleanField('совершеннолетний', default=False, help_text='Отмечает администратор при первом посещении')
    gizmo_id = models.PositiveIntegerField('id в Gizmo', unique=True, null=True, blank=True)
    consent_at = models.DateTimeField('дата согласия на обработку ПДн', null=True, blank=True)
    status = models.CharField('статус', max_length=10, choices=STATUSES, default=ACTIVE)
    registered_at = models.DateTimeField('дата регистрации', default=timezone.now)
    # Нужно Django для входа в админ-панель (/admin/).
    is_staff = models.BooleanField('доступ к админ-панели', default=False)

    objects = UserManager()

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = ['name']

    class Meta:
        verbose_name = 'пользователь'
        verbose_name_plural = 'пользователи'

    def __str__(self):
        return f'{self.name} ({self.phone})'

    @property
    def is_active(self):
        return self.status == self.ACTIVE

    def has_role(self, need: str) -> bool:
        """Есть ли у пользователя права роли `need` (с учётом старших ролей)."""
        return Role.LEVEL[self.role.name] >= Role.LEVEL[need]

    @property
    def is_employee(self):
        return self.has_role(Role.ADMIN)
