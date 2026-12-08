from django.urls import path
from .views import (
    abrir_caja_view,
    cerrar_caja_view,
    reportes_estadisticas_view,
    gestion_mesas_view,
    toggle_habilitar_mesa_view,
    liberar_mesa_view,
    reasignar_mesa_view,
    marcar_pedido_entregado_view,
)

urlpatterns = [
    path('abrir-caja/', abrir_caja_view, name='abrir_caja'),
    path('cerrar-caja/', cerrar_caja_view, name='cerrar_caja'),
    path('reportes/', reportes_estadisticas_view, name='reportes'),
    path('mesas/', gestion_mesas_view, name='gestion_mesas'),
    path('mesas/toggle/<int:mesa_id>/', toggle_habilitar_mesa_view, name='toggle_habilitar_mesa'),
    path('mesas/liberar/<int:mesa_id>/', liberar_mesa_view, name='liberar_mesa'),
    path('mesas/reasignar/<int:venta_id>/', reasignar_mesa_view, name='reasignar_mesa'),
    path('pedidos/entregar/<int:venta_id>/', marcar_pedido_entregado_view, name='marcar_pedido_entregado'),
]