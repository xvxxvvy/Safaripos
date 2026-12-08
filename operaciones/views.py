from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from .models import Jornada, CajaCajero, Mesa
from .forms import AperturaCajaForm
from ventas.models import Venta
from django.db import transaction
from django.db.models import Sum, Count, Avg, F, ExpressionWrapper, DurationField
from django.utils.dateparse import parse_date
from ventas.models import DetalleVenta
from usuarios.decorators import role_required
from django.views.decorators.http import require_POST

@role_required('CAJERO', 'ADMIN')
def abrir_caja_view(request):
    hoy = timezone.localtime(timezone.now()).date()
    
    # BUSCAMOS O CREAMOS LA JORNADA DE HOY DE FORMA SEGURA (Evita el error Unique)
    jornada_activa = Jornada.objects.filter(fecha=hoy).first()

    # Verificar si el cajero ya tiene una caja abierta en esta jornada
    caja_abierta = None
    if jornada_activa and jornada_activa.activa:
        caja_abierta = CajaCajero.objects.filter(jornada=jornada_activa, cajero=request.user, abierta=True).first()
        if caja_abierta:
            return redirect('dashboard_pos')

    if request.method == 'POST':
        form = AperturaCajaForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                jornada_activa, created = Jornada.objects.select_for_update().get_or_create(
                    fecha=hoy,
                    defaults={'abierta_por': request.user, 'activa': True},
                )
                if not created and not jornada_activa.activa:
                    jornada_activa.activa = True
                    jornada_activa.hora_cierre = None
                    jornada_activa.save(update_fields=['activa', 'hora_cierre'])

                caja_abierta = CajaCajero.objects.select_for_update().filter(
                    jornada=jornada_activa, cajero=request.user, abierta=True
                ).exists()
                if caja_abierta:
                    return redirect('dashboard_pos')

                caja = form.save(commit=False)
                caja.jornada = jornada_activa
                caja.cajero = request.user
                caja.abierta = True
                caja.save()

            return redirect('dashboard_pos')
    else:
        form = AperturaCajaForm()

    context = {
        'form': form,
        'jornada_activa': jornada_activa,
    }
    return render(request, 'operaciones/abrir_caja.html', context)


@role_required('CAJERO', 'MESERO', 'ADMIN')
def gestion_mesas_view(request):
    mesas = Mesa.objects.all().order_by('codigo')
    pedidos_pendientes = Venta.objects.filter(
        estado_pedido='PENDIENTE'
    ).select_related('mesa', 'punto_venta').order_by('fecha_creacion')

    mesas_disponibles = Mesa.objects.filter(habilitada=True, estado='DISPONIBLE').order_by('codigo')

    context = {
        'mesas': mesas,
        'pedidos_pendientes': pedidos_pendientes,
        'mesas_disponibles': mesas_disponibles,
    }
    return render(request, 'operaciones/gestion_mesas.html', context)


@role_required('CAJERO', 'MESERO', 'ADMIN')
@require_POST
def toggle_habilitar_mesa_view(request, mesa_id):
    mesa = get_object_or_404(Mesa, id=mesa_id)
    if mesa.estado == 'DISPONIBLE':
        mesa.habilitada = not mesa.habilitada
        mesa.save()
    return redirect('gestion_mesas')


@role_required('CAJERO', 'MESERO', 'ADMIN')
@require_POST
def liberar_mesa_view(request, mesa_id):
    mesa = get_object_or_404(Mesa, id=mesa_id)
    if not Venta.objects.filter(mesa=mesa, estado_pedido='PENDIENTE').exists():
        mesa.estado = 'DISPONIBLE'
        mesa.hora_ocupacion = None
        mesa.save(update_fields=['estado', 'hora_ocupacion'])
    return redirect('gestion_mesas')


@role_required('CAJERO', 'MESERO', 'ADMIN')
@require_POST
def reasignar_mesa_view(request, venta_id):
    venta = get_object_or_404(Venta, id=venta_id)
    nueva_mesa_id = request.POST.get('nueva_mesa_id')
    nueva_mesa = Mesa.objects.filter(
        id=nueva_mesa_id, habilitada=True, estado='DISPONIBLE'
    ).first()
    if nueva_mesa is None:
        return redirect('gestion_mesas')

    with transaction.atomic():
        venta = Venta.objects.select_for_update().select_related('mesa').get(id=venta_id)
        mesa_anterior = venta.mesa
        if nueva_mesa.id == (mesa_anterior.id if mesa_anterior else None):
            return redirect('gestion_mesas')

        nueva_mesa.hora_ocupacion = timezone.now()
        nueva_mesa.estado = 'OCUPADA'
        nueva_mesa.save(update_fields=['hora_ocupacion', 'estado'])

        venta.mesa = nueva_mesa
        venta.tipo_atencion = 'MESA'
        venta.save(update_fields=['mesa', 'tipo_atencion'])

        if mesa_anterior and not Venta.objects.filter(
            mesa=mesa_anterior, estado_pedido='PENDIENTE'
        ).exists():
            mesa_anterior.estado = 'DISPONIBLE'
            mesa_anterior.hora_ocupacion = None
            mesa_anterior.save(update_fields=['estado', 'hora_ocupacion'])

    return redirect('gestion_mesas')


@role_required('CAJERO', 'MESERO', 'ADMIN')
@require_POST
def marcar_pedido_entregado_view(request, venta_id):
    venta = get_object_or_404(Venta, id=venta_id)
    venta.estado_pedido = 'ENTREGADO'
    venta.fecha_entrega = timezone.now()
    venta.save(update_fields=['estado_pedido', 'fecha_entrega'])
    if venta.mesa and not Venta.objects.filter(
        mesa=venta.mesa, estado_pedido='PENDIENTE'
    ).exists():
        mesa = venta.mesa
        mesa.estado = 'DISPONIBLE'
        mesa.hora_ocupacion = None
        mesa.save(update_fields=['estado', 'hora_ocupacion'])
    return redirect('gestion_mesas')

@role_required('CAJERO', 'ADMIN')
def cerrar_caja_view(request):
    """Permite al cajero realizar el arqueo y cierre de su caja individual (Req. 4)"""
    hoy = timezone.localtime(timezone.now()).date()
    jornada_activa = Jornada.objects.filter(fecha=hoy, activa=True).first()
    caja_abierta = CajaCajero.objects.filter(
        jornada=jornada_activa, cajero=request.user, abierta=True
    ).first()

    if not caja_abierta:
        return redirect('abrir_caja')

    # Calcular totales del turno por método de pago
    ventas_turno = caja_abierta.ventas.exclude(estado_pedido='CANCELADO')
    total_efectivo = ventas_turno.filter(metodo_pago='EFECTIVO').aggregate(Sum('total'))['total__sum'] or 0
    total_tarjeta = ventas_turno.filter(metodo_pago='TARJETA').aggregate(Sum('total'))['total__sum'] or 0
    total_fiado = ventas_turno.filter(metodo_pago='FIADO').aggregate(Sum('total'))['total__sum'] or 0
    efectivo_esperado = caja_abierta.monto_inicial + total_efectivo

    if request.method == 'POST':
        try:
            monto_declarado = int(request.POST.get('monto_final_declarado', ''))
        except (TypeError, ValueError):
            monto_declarado = -1
        if monto_declarado < 0:
            context = {
                'caja': caja_abierta,
                'total_efectivo': total_efectivo,
                'total_tarjeta': total_tarjeta,
                'total_fiado': total_fiado,
                'efectivo_esperado': efectivo_esperado,
                'cantidad_ventas': ventas_turno.count(),
                'error': 'Ingrese un monto válido y no negativo.',
            }
            return render(request, 'operaciones/cerrar_caja.html', context)

        cerrar_jornada_completa = request.POST.get('cerrar_jornada') == 'on'
        with transaction.atomic():
            caja_abierta = CajaCajero.objects.select_for_update().get(pk=caja_abierta.pk)
            if not caja_abierta.abierta:
                return redirect('abrir_caja')
            caja_abierta.monto_final_declarado = monto_declarado
            caja_abierta.hora_cierre = timezone.now()
            caja_abierta.abierta = False
            caja_abierta.save(update_fields=['monto_final_declarado', 'hora_cierre', 'abierta'])

            if cerrar_jornada_completa:
                otras_abiertas = CajaCajero.objects.filter(
                    jornada=jornada_activa, abierta=True
                ).exists()
                if not otras_abiertas:
                    jornada_activa.activa = False
                    jornada_activa.hora_cierre = timezone.now()
                    jornada_activa.save(update_fields=['activa', 'hora_cierre'])

        return redirect('login')

    context = {
        'caja': caja_abierta,
        'total_efectivo': total_efectivo,
        'total_tarjeta': total_tarjeta,
        'total_fiado': total_fiado,
        'efectivo_esperado': efectivo_esperado,
        'cantidad_ventas': ventas_turno.count(),
    }
    return render(request, 'operaciones/cerrar_caja.html', context)


@role_required('ADMIN')
def reportes_estadisticas_view(request):
    """Dashboard de ventas, productos más vendidos, fiados y tiempos de espera (Req. 12, 16 y 18)"""
    fecha_inicio_str = request.GET.get('fecha_inicio')
    fecha_fin_str = request.GET.get('fecha_fin')

    hoy = timezone.localtime(timezone.now()).date()
    fecha_inicio = parse_date(fecha_inicio_str) if fecha_inicio_str else hoy
    fecha_fin = parse_date(fecha_fin_str) if fecha_fin_str else hoy
    if fecha_inicio is None:
        fecha_inicio = hoy
    if fecha_fin is None:
        fecha_fin = hoy
    if fecha_inicio > fecha_fin:
        fecha_inicio, fecha_fin = fecha_fin, fecha_inicio

    ventas_filtradas = Venta.objects.filter(
        fecha_creacion__date__range=[fecha_inicio, fecha_fin]
    ).exclude(estado_pedido='CANCELADO')

    # 1. Resumen financiero
    total_recaudado = ventas_filtradas.aggregate(Sum('total'))['total__sum'] or 0
    total_ordenes = ventas_filtradas.count()

    # 2. Ranking productos más vendidos (Req. 18)
    productos_top = DetalleVenta.objects.filter(
        venta__in=ventas_filtradas
    ).values('producto__nombre').annotate(
        total_unidades=Sum('cantidad'),
        total_ingresos=Sum(F('cantidad') * F('precio_unitario'))
    ).order_by('-total_unidades')[:10]

    # 3. Control de tiempos de atención y entrega (Req. 15, 16 y 18)
    ventas_entregadas = ventas_filtradas.filter(
        estado_pedido='ENTREGADO', fecha_entrega__isnull=False
    ).annotate(
        demora=ExpressionWrapper(F('fecha_entrega') - F('fecha_creacion'), output_field=DurationField())
    )
    tiempo_promedio = ventas_entregadas.aggregate(Avg('demora'))['demora__avg']
    minutos_promedio = round(tiempo_promedio.total_seconds() / 60, 1) if tiempo_promedio else 0

    # 4. Deuda acumulada por consumo interno / fiado (Req. 12)
    deudas_trabajadores = ventas_filtradas.filter(
        metodo_pago='FIADO', trabajador_fiado__isnull=False
    ).values('trabajador_fiado__nombre', 'trabajador_fiado__rut').annotate(
        total_fiado=Sum('total'),
        cantidad_consumos=Count('id')
    ).order_by('-total_fiado')

    context = {
        'fecha_inicio': fecha_inicio.strftime('%Y-%m-%d'),
        'fecha_fin': fecha_fin.strftime('%Y-%m-%d'),
        'total_recaudado': total_recaudado,
        'total_ordenes': total_ordenes,
        'productos_top': productos_top,
        'minutos_promedio': minutos_promedio,
        'ventas_entregadas_count': ventas_entregadas.count(),
        'deudas_trabajadores': deudas_trabajadores,
    }
    return render(request, 'operaciones/reportes.html', context)