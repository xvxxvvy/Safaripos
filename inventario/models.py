from django.db import models

class PuntoVenta(models.Model):
    nombre = models.CharField(max_length=100)  # Ej: Restaurant, Punto Peluches, Heladería
    activo = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre

class Categoria(models.Model):
    nombre = models.CharField(max_length=100)

    def __str__(self):
        return self.nombre

class Producto(models.Model):
    TIPO_DESTINO = (
        ('COCINA', 'Elaboración Propia (Ticket Cocina)'),
        ('BARRA', 'Terminado / Juego (Ticket Barra)'),
    )
    nombre = models.CharField(max_length=150)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT)
    precio_base = models.PositiveIntegerField()
    tipo = models.CharField(max_length=10, choices=TIPO_DESTINO, default='BARRA')
    puntos_venta = models.ManyToManyField(PuntoVenta, related_name='productos')
    activo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} (${self.precio_base})"