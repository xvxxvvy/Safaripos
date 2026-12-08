import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from inventario.models import Categoria, Producto, PuntoVenta
from operaciones.models import CajaCajero, Jornada, Mesa
from usuarios.models import TrabajadorInterno
from ventas.models import Venta


class ProcesarVentaValidacionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='cajero',
            password='1234',
            rol='CAJERO',
        )
        self.punto_venta = PuntoVenta.objects.create(
            nombre='Barra Principal',
            activo=True,
        )
        self.jornada = Jornada.objects.create(
            abierta_por=self.user,
            activa=True,
        )
        # Forzar la misma fecha UTC que consulta procesar_venta_view (evita desfase horario nocturno)
        Jornada.objects.filter(pk=self.jornada.pk).update(
            fecha=timezone.localtime(timezone.now()).date()
        )
        self.jornada.refresh_from_db()

        self.caja = CajaCajero.objects.create(
            jornada=self.jornada,
            cajero=self.user,
            punto_venta=self.punto_venta,
            monto_inicial=0,
            abierta=True,
        )
        self.categoria = Categoria.objects.create(nombre='Bebestibles')
        self.producto = Producto.objects.create(
            nombre='Café',
            categoria=self.categoria,
            precio_base=1500,
            tipo='BARRA',
            activo=True,
        )
        self.producto.puntos_venta.add(self.punto_venta)
        self.mesa = Mesa.objects.create(
            codigo='A1',
            estado='DISPONIBLE',
            habilitada=True,
        )
        self.client.force_login(self.user)
        self.url_procesar = reverse('procesar_venta')

    def test_fiado_requiere_trabajador(self):
        payload = {
            'items': [{
                'id': self.producto.id,
                'nombre': self.producto.nombre,
                'cantidad': 1,
                'precio_unitario': 1500,
                'observacion': '',
            }],
            'tipo_atencion': 'RAPIDA',
            'mesa_id': '',
            'metodo_pago': 'FIADO',
            'trabajador_id': '',
        }

        response = self.client.post(
            self.url_procesar,
            data=json.dumps(payload),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('trabajador', json.loads(response.content)['mensaje'].lower())

    def test_venta_en_mesa_requiere_mesa(self):
        payload = {
            'items': [{
                'id': self.producto.id,
                'nombre': self.producto.nombre,
                'cantidad': 1,
                'precio_unitario': 1500,
                'observacion': '',
            }],
            'tipo_atencion': 'MESA',
            'mesa_id': '',
            'metodo_pago': 'EFECTIVO',
            'trabajador_id': '',
        }

        response = self.client.post(
            self.url_procesar,
            data=json.dumps(payload),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('mesa', json.loads(response.content)['mensaje'].lower())

    def test_producto_fuera_del_punto_no_crea_venta(self):
        otro_punto = PuntoVenta.objects.create(nombre='Heladería')
        otro_producto = Producto.objects.create(
            nombre='Helado',
            categoria=self.categoria,
            precio_base=2000,
            tipo='BARRA',
            activo=True,
        )
        otro_producto.puntos_venta.add(otro_punto)
        payload = {
            'items': [{
                'id': otro_producto.id,
                'cantidad': 1,
                'precio_unitario': 2000,
                'observacion': '',
            }],
            'tipo_atencion': 'RAPIDA',
            'mesa_id': '',
            'metodo_pago': 'EFECTIVO',
            'trabajador_id': '',
        }
        response = self.client.post(
            self.url_procesar,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Venta.objects.exists())

    def test_cantidad_invalida_no_cambia_mesa(self):
        payload = {
            'items': [{
                'id': self.producto.id,
                'cantidad': 0,
                'precio_unitario': 1500,
                'observacion': '',
            }],
            'tipo_atencion': 'MESA',
            'mesa_id': self.mesa.id,
            'metodo_pago': 'EFECTIVO',
            'trabajador_id': '',
        }
        response = self.client.post(
            self.url_procesar,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.mesa.refresh_from_db()
        self.assertEqual(self.mesa.estado, 'DISPONIBLE')
        self.assertFalse(Venta.objects.exists())

    def test_fiado_activo_crea_venta(self):
        trabajador = TrabajadorInterno.objects.create(
            nombre='Ana',
            rut='11.111.111-1',
            activo=True,
        )
        payload = {
            'items': [{
                'id': self.producto.id,
                'cantidad': 2,
                'precio_unitario': 1500,
                'observacion': 'Sin hielo',
            }],
            'tipo_atencion': 'RAPIDA',
            'mesa_id': '',
            'metodo_pago': 'FIADO',
            'trabajador_id': trabajador.id,
        }
        response = self.client.post(
            self.url_procesar,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        venta = Venta.objects.get()
        self.assertEqual(venta.total, 3000)
        self.assertEqual(venta.trabajador_fiado, trabajador)