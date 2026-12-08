from django.db import models
from django.conf import settings
from django.utils import timezone
from inventario.models import PuntoVenta

class Jornada(models.Model):
    """El primer cajero abre la jornada del día; los demás se unen (Req. 3)"""
    fecha = models.DateField(default=timezone.localdate, unique=True)
    abierta_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    hora_apertura = models.DateTimeField(auto_now_add=True)
    hora_cierre = models.DateTimeField(null=True, blank=True)
    activa = models.BooleanField(default=True)

    def __str__(self):
        return f"Jornada {self.fecha} ({'Activa' if self.activa else 'Cerrada'})"

class CajaCajero(models.Model):
    """Caja chica individual por cajero dentro de la jornada activa (Req. 4)"""
    jornada = models.ForeignKey(Jornada, on_delete=models.PROTECT, related_name='cajas')
    cajero = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    punto_venta = models.ForeignKey(PuntoVenta, on_delete=models.PROTECT)
    monto_inicial = models.PositiveIntegerField(default=0)
    monto_final_declarado = models.PositiveIntegerField(null=True, blank=True)
    hora_apertura = models.DateTimeField(auto_now_add=True)
    hora_cierre = models.DateTimeField(null=True, blank=True)
    abierta = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('jornada', 'cajero'),
                condition=models.Q(abierta=True),
                name='unique_caja_abierta_por_cajero',
            )
        ]

    def __str__(self):
        return f"Caja {self.cajero.username} - {self.punto_venta.nombre}"

class Mesa(models.Model):
    """Mesas A1 a H7 habilitables según concurrencia (Req. 6 y 17)"""
    ESTADOS = (
        ('DISPONIBLE', 'Disponible'),
        ('OCUPADA', 'Ocupada'),
    )
    codigo = models.CharField(max_length=5, unique=True)  # A1..H7
    habilitada = models.BooleanField(default=True)        # Series F, G, H se habilitan en alta demanda
    estado = models.CharField(max_length=15, choices=ESTADOS, default='DISPONIBLE')
    hora_ocupacion = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Mesa {self.codigo} ({self.get_estado_display()})"