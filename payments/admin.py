from django.contrib import admin

from .models import Payment, Refund


class RefundInline(admin.TabularInline):
    model = Refund
    extra = 0
    readonly_fields = ['amount', 'reason', 'employee', 'created_at', 'status']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'purpose', 'amount', 'status', 'created_at', 'paid_at']
    list_filter = ['purpose', 'status']
    search_fields = ['user__phone', 'provider_id']
    readonly_fields = ['provider_id', 'receipt_url', 'created_at', 'paid_at']
    inlines = [RefundInline]


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ['payment', 'amount', 'reason', 'employee', 'created_at', 'status']
