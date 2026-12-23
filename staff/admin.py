from django.contrib import admin

from .models import ChangeLog, Fault


@admin.register(Fault)
class FaultAdmin(admin.ModelAdmin):
    list_display = ['seat', 'description', 'found_at', 'found_by', 'fixed_at', 'fixed_by']
    list_filter = ['seat']


@admin.register(ChangeLog)
class ChangeLogAdmin(admin.ModelAdmin):
    list_display = ['at', 'user', 'object_name', 'record_id', 'field', 'old_value', 'new_value']
    list_filter = ['object_name', 'user']

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
