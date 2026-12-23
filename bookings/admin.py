from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['seat', 'client', 'kind', 'start', 'end', 'price', 'status']
    list_filter = ['status', 'kind', 'seat__room__zone']
    search_fields = ['client__phone', 'client__name']
    date_hierarchy = 'start'
    raw_id_fields = ['client', 'marked_by']
