from django.contrib.auth.models import AbstractUser
from django.db import models

class Usuario(AbstractUser):
    ROLES = (
        ('ADMIN', 'Administrador'),
        ('CAJERO', 'Cajero'),
        ('MESERO', 'Mesero'),
    )
    rol = models.CharField(max_length=10, choices=ROLES, default='CAJERO')

    def __str__(self):
        return f"{self.username} ({self.get_rol_display()})"

class TrabajadorInterno(models.Model):
    """Para gestionar el consumo interno o 'fiado' del personal (Req. 12)"""
    nombre = models.CharField(max_length=150)
    rut = models.CharField(max_length=15, unique=True)
    area = models.CharField(max_length=100, blank=True)
    activo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} - {self.rut}"