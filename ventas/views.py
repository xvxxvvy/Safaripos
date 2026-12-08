import json
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import PermissionDenied

from inventario.models import Producto, Categoria
from operaciones.models import Jornada, CajaCajero, Mesa
from usuarios.models import TrabajadorInterno
from .models import Venta, DetalleVenta
from usuarios.decorators import role_required
import re

@role_required('CAJERO', 'ADMIN')
def dashboard_pos_view(request):
    hoy = timezone.localtime(timezone.now()).date()
    jornada_activa = Jornada.objects.filter(fecha=hoy, activa=True).first()
    
    if not jornada_activa:
        return redirect('abrir_caja')

    caja_abierta = CajaCajero.objects.filter(
        jornada=jornada_activa, 
        cajero=request.user, 
        abierta=True
    ).first()

    if not caja_abierta:
        return redirect('abrir_caja')

    # Filtrar productos disponibles específicamente para el Punto de Venta de la caja (Req. 5)
    productos = Producto.objects.filter(
        puntos_venta=caja_abierta.punto_venta, 
        activo=True
    ).select_related('categoria')
    
    categorias = Categoria.objects.filter(producto__in=productos).distinct()
    mesas = Mesa.objects.filter(habilitada=True, estado='DISPONIBLE').order_by('codigo')
    trabajadores = TrabajadorInterno.objects.filter(activo=True).order_by('nombre')

    context = {
        'caja': caja_abierta,
        'productos': productos,
        'categorias': categorias,
        'mesas': mesas,
        'trabajadores': trabajadores,
    }
    return render(request, 'ventas/pos_tactil.html', context)


@role_required('CAJERO', 'ADMIN')
@transaction.atomic
def procesar_venta_view(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'mensaje': 'Método no permitido'}, status=405)

    hoy = timezone.localtime(timezone.now()).date()
    jornada_activa = Jornada.objects.filter(fecha=hoy, activa=True).first()
    caja_abierta = CajaCajero.objects.filter(jornada=jornada_activa, cajero=request.user, abierta=True).first()

    if not caja_abierta:
        return JsonResponse({'status': 'error', 'mensaje': 'No tiene una caja abierta'}, status=400)

    try:
        data = json.loads(request.body)
        items = data.get('items', [])
        tipo_atencion = data.get('tipo_atencion', 'RAPIDA')
        mesa_id = data.get('mesa_id')
        metodo_pago = data.get('metodo_pago', 'EFECTIVO')
        trabajador_id = data.get('trabajador_id')

        if tipo_atencion not in ('RAPIDA', 'MESA'):
            return JsonResponse({'status': 'error', 'mensaje': 'Tipo de atención inválido'}, status=400)
        if metodo_pago not in ('EFECTIVO', 'TARJETA', 'FIADO'):
            return JsonResponse({'status': 'error', 'mensaje': 'Método de pago inválido'}, status=400)
        if not isinstance(items, list):
            return JsonResponse({'status': 'error', 'mensaje': 'Formato de productos inválido'}, status=400)

        if not items:
            return JsonResponse({'status': 'error', 'mensaje': 'El carrito está vacío'}, status=400)

        if tipo_atencion == 'MESA':
            if not mesa_id:
                return JsonResponse({'status': 'error', 'mensaje': 'Debe seleccionar una mesa para una venta en mesa.'}, status=400)
            mesa_obj = Mesa.objects.select_for_update().filter(
                id=mesa_id, habilitada=True, estado='DISPONIBLE'
            ).first()
            if mesa_obj is None:
                return JsonResponse({'status': 'error', 'mensaje': 'La mesa no está disponible'}, status=400)
        else:
            mesa_obj = None

        if metodo_pago == 'FIADO':
            if not trabajador_id:
                return JsonResponse({'status': 'error', 'mensaje': 'Debe seleccionar un trabajador para un consumo fiado.'}, status=400)
            trabajador_obj = TrabajadorInterno.objects.filter(
                id=trabajador_id, activo=True
            ).first()
            if trabajador_obj is None:
                return JsonResponse({'status': 'error', 'mensaje': 'Trabajador fiado inválido'}, status=400)
        else:
            trabajador_obj = None

        lineas = []
        total_calculado = 0
        for item in items:
            if not isinstance(item, dict):
                return JsonResponse({'status': 'error', 'mensaje': 'Formato de ítem inválido'}, status=400)
            try:
                cantidad = int(item['cantidad'])
                precio_unitario = int(item['precio_unitario'])
                producto_id = int(item['id'])
            except (KeyError, TypeError, ValueError):
                return JsonResponse({'status': 'error', 'mensaje': 'Datos de producto inválidos'}, status=400)
            if cantidad <= 0:
                return JsonResponse({'status': 'error', 'mensaje': 'La cantidad debe ser mayor que cero'}, status=400)
            if precio_unitario < 0:
                return JsonResponse({'status': 'error', 'mensaje': 'El precio no puede ser negativo'}, status=400)

            producto = Producto.objects.filter(
                id=producto_id, activo=True, puntos_venta=caja_abierta.punto_venta
            ).first()
            if producto is None:
                return JsonResponse({'status': 'error', 'mensaje': 'Producto no disponible en este punto de venta'}, status=400)
            observacion = str(item.get('observacion', '')).strip()[:200]
            observacion = re.sub(r'<[^>]*>', '', observacion)
            lineas.append((producto, cantidad, precio_unitario, observacion))
            total_calculado += (cantidad * precio_unitario)

        venta = Venta.objects.create(
            caja=caja_abierta,
            punto_venta=caja_abierta.punto_venta,
            atendido_por=request.user,
            tipo_atencion=tipo_atencion,
            mesa=mesa_obj,
            metodo_pago=metodo_pago,
            trabajador_fiado=trabajador_obj,
            total=total_calculado
        )

        if mesa_obj is not None:
            mesa_obj.estado = 'OCUPADA'
            mesa_obj.hora_ocupacion = timezone.now()
            mesa_obj.save(update_fields=['estado', 'hora_ocupacion'])

        for producto, cantidad, precio_unitario, observacion in lineas:
            DetalleVenta.objects.create(
                venta=venta,
                producto=producto,
                cantidad=cantidad,
                precio_unitario=precio_unitario,
                observacion=observacion
            )


        return JsonResponse({
            'status': 'ok',
            'venta_id': venta.id,
            'redirect_url': f'/ventas/tickets/{venta.id}/'
        })

    except json.JSONDecodeError:
        return JsonResponse({'status': 'error', 'mensaje': 'JSON inválido'}, status=400)
    except (TypeError, ValueError):
        return JsonResponse({'status': 'error', 'mensaje': 'Datos de venta inválidos'}, status=400)
    except Exception:
        return JsonResponse({'status': 'error', 'mensaje': 'No se pudo procesar la venta'}, status=400)


@role_required('CAJERO', 'MESERO', 'ADMIN')
def ver_tickets_view(request, venta_id):
    """Genera de manera digital los 3 puntos de impresión / tickets (Req. 10 y 11)"""
    venta = get_object_or_404(Venta, id=venta_id)
    if not request.user.is_superuser and request.user.rol != 'ADMIN' and venta.caja.cajero_id != request.user.id:
        raise PermissionDenied
    detalles = venta.detalles.select_related('producto').all()

    items_cocina = [d for d in detalles if d.producto.tipo == 'COCINA']
    items_barra = [d for d in detalles if d.producto.tipo == 'BARRA']

    context = {
        'venta': venta,
        'detalles': detalles,
        'items_cocina': items_cocina,
        'items_barra': items_barra,
    }
    return render(request, 'ventas/tickets_digitales.html', context)