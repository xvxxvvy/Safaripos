from django.db import models
from django.conf import settings
from inventario.models import Producto, PuntoVenta
from operaciones.models import CajaCajero, Mesa
from usuarios.models import TrabajadorInterno

class Venta(models.Model):
    TIPO_ATENCION = (
        ('RAPIDA', 'Venta Rápida (Retiro en Barra)'),
        ('MESA', 'Consumo en Mesa'),
    )
    METODO_PAGO = (
        ('EFECTIVO', 'Efectivo'),
        ('TARJETA', 'Tarjeta / Débito / Crédito'),
        ('FIADO', 'Consumo Interno Personal'),
    )
    ESTADOS_PEDIDO = (
        ('PENDIENTE', 'En Preparación'),
        ('ENTREGADO', 'Entregado al Cliente'),
        ('CANCELADO', 'Cancelado'),
    )

    caja = models.ForeignKey(CajaCajero, on_delete=models.PROTECT, related_name='ventas')
    punto_venta = models.ForeignKey(PuntoVenta, on_delete=models.PROTECT)
    atendido_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    
    tipo_atencion = models.CharField(max_length=10, choices=TIPO_ATENCION, default='RAPIDA')
    mesa = models.ForeignKey(Mesa, on_delete=models.SET_NULL, null=True, blank=True)
    
    metodo_pago = models.CharField(max_length=10, choices=METODO_PAGO, default='EFECTIVO')
    trabajador_fiado = models.ForeignKey(TrabajadorInterno, on_delete=models.SET_NULL, null=True, blank=True)
    
    estado_pedido = models.CharField(max_length=15, choices=ESTADOS_PEDIDO, default='PENDIENTE')
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_entrega = models.DateTimeField(null=True, blank=True)  # Para medir tiempos de espera (Req. 15)
    total = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Orden #{self.id} - ${self.total}"

class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.PositiveIntegerField(default=1)
    precio_unitario = models.PositiveIntegerField()  # Guarda precio base o precio convenio (Req. 9)
    observacion = models.CharField(max_length=200, blank=True)  # Ej: "sin mayonesa" (Req. 14)

    @property
    def subtotal(self):
        return self.cantidad * self.precio_unitario