from django.contrib import admin

from .models import PcConfig, Room, Seat, Setting, Tariff, TariffKind, Zone


class RoomInline(admin.TabularInline):
    model = Room
    extra = 0


class TariffInline(admin.TabularInline):
    model = Tariff
    extra = 0


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ['name', 'seats_per_room']
    inlines = [RoomInline, TariffInline]


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ['number', 'room', 'config', 'gizmo_pc_id', 'under_maintenance']
    list_filter = ['room__zone', 'under_maintenance']
    list_editable = ['under_maintenance']


@admin.register(Tariff)
class TariffAdmin(admin.ModelAdmin):
    list_display = ['zone', 'kind', 'day_type', 'price']
    list_filter = ['zone', 'kind', 'day_type']
    list_editable = ['price']


@admin.register(Setting)
class SettingAdmin(admin.ModelAdmin):
    list_display = ['key', 'value', 'description']
    list_editable = ['value']


admin.site.register(PcConfig)
admin.site.register(TariffKind)
admin.site.register(Room)
