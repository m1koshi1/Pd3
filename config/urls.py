"""Корневые маршруты проекта."""
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = 'EASY GAME — админ-панель'
admin.site.site_title = 'EASY GAME'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('booking/', include('bookings.urls')),
    path('pay/', include('payments.urls')),
    path('notifications/', include('notifications.urls')),
    path('staff/', include('staff.urls')),
    path('', include('club.urls')),
]
