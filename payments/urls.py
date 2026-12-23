from django.urls import path

from . import views

app_name = 'payments'

urlpatterns = [
    path('<int:pk>/', views.checkout, name='checkout'),
    path('<int:pk>/receipt/', views.receipt, name='receipt'),
    path('operations/', views.operations, name='operations'),
]
