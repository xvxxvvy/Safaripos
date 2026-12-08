import os
import django

# Configurar entorno de Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from usuarios.models import Usuario, TrabajadorInterno
from inventario.models import PuntoVenta, Categoria, Producto
from operaciones.models import Mesa

def ejecutar_seed():
    print("Iniciando la carga de datos iniciales para Parque Safari...")

    # 1. Crear Puntos de Venta (Requerimiento 2)
    puntos = ["Restaurant", "Punto Peluches", "Heladería", "Barra Principal"]
    pv_objs = {}
    for p in puntos:
        obj, created = PuntoVenta.objects.get_or_create(nombre=p)
        pv_objs[p] = obj
    print("-> Puntos de Venta creados.")

    # 2. Crear Mesas de A1 hasta H7 (Requerimiento 6)
    # Habituales A-E (habilitadas), F-H para alta concurrencia
    letras = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    for letra in letras:
        for num in range(1, 8):
            codigo = f"{letra}{num}"
            habilitada = True if letra in ['A', 'B', 'C', 'D', 'E'] else False
            Mesa.objects.get_or_create(
                codigo=codigo,
                defaults={'habilitada': habilitada, 'estado': 'DISPONIBLE'}
            )
    print("-> Mesas (A1 a H7) configuradas correctamente.")

    # 3. Crear Categorías y Productos (Requerimiento 5 y 10)
    cat_comida, _ = Categoria.objects.get_or_create(nombre="Comida Rápida")
    cat_bebestibles, _ = Categoria.objects.get_or_create(nombre="Bebestibles")
    cat_juegos, _ = Categoria.objects.get_or_create(nombre="Actividades y Juegos")

    # Productos de elaboración propia (Cocina)
    p1, _ = Producto.objects.get_or_create(
        nombre="Completo Italiano",
        defaults={
            'categoria': cat_comida,
            'precio_base': 2500,
            'tipo': 'COCINA'
        }
    )
    p1.puntos_venta.add(pv_objs["Restaurant"])

    # Productos terminados (Barra)
    p2, _ = Producto.objects.get_or_create(
        nombre="Bebida Lata 350cc",
        defaults={
            'categoria': cat_bebestibles,
            'precio_base': 1500,
            'tipo': 'BARRA'
        }
    )
    p2.puntos_venta.add(pv_objs["Restaurant"], pv_objs["Heladería"], pv_objs["Barra Principal"])

    # Tickets para juegos / actividades
    p3, _ = Producto.objects.get_or_create(
        nombre="Ticket Tirolesa",
        defaults={
            'categoria': cat_juegos,
            'precio_base': 5000,
            'tipo': 'BARRA'
        }
    )
    p3.puntos_venta.add(pv_objs["Punto Peluches"])
    print("-> Categorías, productos y asignación a menús listas.")

    # 4. Crear Trabajadores para consumo interno / fiado (Requerimiento 12)
    TrabajadorInterno.objects.get_or_create(
        rut="12.345.678-9",
        defaults={'nombre': "Carlos Pérez", 'area': "Operaciones Parque"}
    )
    print("-> Trabajadores internos configurados.")
    print("¡Seed ejecutado con éxito!")

if __name__ == '__main__':
    ejecutar_seed()