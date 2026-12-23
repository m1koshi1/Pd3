from django.urls import path

from . import views

app_name = 'staff'

urlpatterns = [
    path('', views.shift, name='shift'),
    path('booking/<uuid:group>/', views.booking_action, name='booking_action'),
    path('client/<int:user_id>/adult/', views.client_adult, name='client_adult'),
    path('hall/', views.hall, name='hall'),
    path('hall/<int:number>/maintenance/', views.seat_maintenance, name='seat_maintenance'),
]
