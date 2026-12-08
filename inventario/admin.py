from django.contrib import admin
from .models import PuntoVenta, Categoria, Producto

admin.site.register(PuntoVenta)
admin.site.register(Categoria)
admin.site.register(Producto)