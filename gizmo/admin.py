from django.contrib import admin

from .models import EmulatedAccount, GizmoCredit


@admin.register(GizmoCredit)
class GizmoCreditAdmin(admin.ModelAdmin):
    list_display = ['payment', 'operation_key', 'status', 'attempts', 'last_attempt_at']
    list_filter = ['status']


@admin.register(EmulatedAccount)
class EmulatedAccountAdmin(admin.ModelAdmin):
    list_display = ['user', 'balance', 'updated_at']
    search_fields = ['user__phone', 'user__name']
