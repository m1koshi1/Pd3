"""Заполняет справочник ролей (таблица 17)."""
from django.db import migrations

ROLES = ['client', 'admin', 'senior', 'manager']


def create_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    for name in ROLES:
        Role.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_initial')]
    operations = [migrations.RunPython(create_roles, migrations.RunPython.noop)]
