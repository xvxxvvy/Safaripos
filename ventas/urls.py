from django.urls import path
from .views import dashboard_pos_view, procesar_venta_view, ver_tickets_view

urlpatterns = [
    path('pos/', dashboard_pos_view, name='dashboard_pos'),
    path('procesar/', procesar_venta_view, name='procesar_venta'),
    path('tickets/<int:venta_id>/', ver_tickets_view, name='ver_tickets'),
]