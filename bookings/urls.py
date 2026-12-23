from django.urls import path

from . import views

app_name = 'bookings'

urlpatterns = [
    path('seat/<int:number>/', views.book, name='book'),
    path('<uuid:group>/cancel/', views.cancel, name='cancel'),
    path('history/', views.history, name='history'),
    path('api/hall/', views.api_hall, name='api_hall'),
    path('api/seat/<int:number>/busy/', views.api_busy, name='api_busy'),
    path('api/seat/<int:number>/quote/', views.api_quote, name='api_quote'),
]
