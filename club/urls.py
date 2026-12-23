from django.urls import path

from . import views

app_name = 'club'

urlpatterns = [
    path('', views.home, name='home'),
    path('club/', views.contacts, name='contacts'),
    path('hall/', views.hall, name='hall'),
    path('hall/seat/<int:number>/', views.seat_detail, name='seat'),
    path('prices/', views.prices, name='prices'),
    path('privacy/', views.privacy, name='privacy'),
]
