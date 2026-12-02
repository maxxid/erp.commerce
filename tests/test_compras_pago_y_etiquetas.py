"""Tests del pago de mercadería desde la caja y de la bandeja de etiquetas.

Cargar mercadería tenía dos huecos: si el proveedor no existía no había forma de
darlo de alta ahí mismo, y si se pagaba con plata de la caja había que registrar
el egreso a mano después. El segundo es el que rompe el arqueo: la plata sale
del cajón y el sistema la sigue esperando.

La bandeja de pendientes responde "qué me falta etiquetar" sin ventana de
fechas: un precio cambiado y nunca reimpreso sigue pendiente.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models as _m  # noqa: F401
from app.database import Base
from app.models.movimiento_caja import MovimientoCaja
from app.models.producto import Producto
from app.models.proveedor import Proveedor
from app.models.usuario import Usuario
from app.models import Sucursal
from app.services import caja_service, etiquetas_service
from app.routers import compras as router_compras

UTC = timezone.utc


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        session.add(Sucursal(id=1, nombre="Principal"))
        session.flush()
        session.add(Usuario(
            username=f"cmp_{uuid.uuid4().hex[:8]}", nombre="Encargado",
            password_hash="x", rol="admin", activo=True,
        ))
        session.add(Proveedor(nombre="Distribuidora Norte"))
        session.commit()
        yield session
    finally:
        session.close()


def _usuario(db):
    return db.query(Usuario).first()


def _proveedor(db):
    return db.query(Proveedor).first()


def _payload(db, **extra):
    base = dict(
        proveedor_id=_proveedor(db).id,
        notas="",
        recibir_directo=True,
        items=[{
            "producto": "Gaseosa Cola 2.25 L",
            "codigo_barras": "7790001234567",
            "cantidad": 10,
            "precio": 1000,
            "precio_venta": 1500,
            "categoria_id": None,
            "sector_id": None,
        }],
    )
    base.update(extra)
    return router_compras.CompraCreate(**base)


class TestPagoDesdeCaja:
    def test_registra_el_egreso_al_confirmar_la_compra(self, db):
        caja_service.abrir_caja(db, 50000.0, _usuario(db).id)

        router_compras.crear(_payload(db, pagar_con_caja=True), db=db, user=_usuario(db))

        egreso = db.query(MovimientoCaja).filter(
            MovimientoCaja.tipo == "egreso",
            MovimientoCaja.referencia_tipo == "pago_proveedor",
        ).one()
        assert egreso.monto == 10000.0
        assert egreso.medio_pago == "efectivo"
        assert "Distribuidora Norte" in egreso.descripcion

    def test_el_pago_baja_el_esperado_del_cajon(self, db):
        caja_service.abrir_caja(db, 50000.0, _usuario(db).id)

        router_compras.crear(_payload(db, pagar_con_caja=True), db=db, user=_usuario(db))

        saldo = caja_service.obtener_saldo_por_medio(db)["efectivo"]["esperado"]
        assert saldo == 40000.0

    def test_sin_pagar_no_toca_la_caja(self, db):
        caja_service.abrir_caja(db, 50000.0, _usuario(db).id)

        router_compras.crear(_payload(db), db=db, user=_usuario(db))

        assert db.query(MovimientoCaja).filter(
            MovimientoCaja.referencia_tipo == "pago_proveedor"
        ).count() == 0
        assert caja_service.obtener_saldo_por_medio(db)["efectivo"]["esperado"] == 50000.0

    def test_puede_pagarse_desde_una_cuenta_digital(self, db):
        caja_service.abrir_caja(
            db, 50000.0, _usuario(db).id, saldos_cuentas={"smartpoint": 30000.0},
        )

        router_compras.crear(
            _payload(db, pagar_con_caja=True, medio_pago_caja="smartpoint"),
            db=db, user=_usuario(db),
        )

        saldos = caja_service.obtener_saldo_por_medio(db)
        assert saldos["smartpoint"]["esperado"] == 20000.0
        assert saldos["efectivo"]["esperado"] == 50000.0

    def test_la_compra_se_guarda_aunque_la_caja_este_cerrada(self, db):
        resp = router_compras.crear(
            _payload(db, pagar_con_caja=True), db=db, user=_usuario(db),
        )

        # La mercadería entra igual: perder la carga por no poder pagar sería peor.
        assert resp.data["estado"] == "recibida"
        assert "no se registró el pago" in resp.message
        assert db.query(MovimientoCaja).filter(
            MovimientoCaja.referencia_tipo == "pago_proveedor"
        ).count() == 0

    def test_el_mensaje_dice_cuanto_se_pago(self, db):
        caja_service.abrir_caja(db, 50000.0, _usuario(db).id)

        resp = router_compras.crear(_payload(db, pagar_con_caja=True), db=db, user=_usuario(db))

        assert "pagado" in resp.message
        assert "10,000" in resp.message


def _producto(db, nombre, precio_venta, precio_etiqueta):
    p = Producto(
        codigo_barras=f"7790{uuid.uuid4().int % 10**9:09d}",
        nombre=nombre,
        precio_venta=precio_venta,
        precio_etiqueta=precio_etiqueta,
        activo=True,
        controla_stock=True,
        stock_actual=10,
        ia_analizado=True,
    )
    db.add(p)
    db.flush()
    return p


class TestBandejaDePendientes:
    def test_un_nunca_impreso_aparece_como_sin_etiqueta(self, db):
        _producto(db, "Yerba Nueva", 3000.0, None)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["totales"]["sin_etiqueta"] == 1
        assert data["sin_etiqueta"][0]["nombre"] == "Yerba Nueva"

    def test_un_precio_cambiado_aparece_con_la_diferencia(self, db):
        _producto(db, "Yerba Vieja", 3500.0, 3000.0)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        fila = data["precio_cambiado"][0]
        assert fila["precio_venta"] == 3500.0
        assert fila["precio_etiqueta"] == 3000.0
        assert fila["diferencia"] == 500.0

    def test_lo_ya_impreso_al_mismo_precio_no_molesta(self, db):
        _producto(db, "Al Dia", 3000.0, 3000.0)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["totales"]["total"] == 0

    def test_el_cambio_viejo_sigue_pendiente(self, db):
        """No hay ventana: cambiar el precio y no reimprimir no se vence solo."""
        p = _producto(db, "Viejo", 4000.0, 3000.0)
        p.updated_at = datetime.now(UTC) - timedelta(days=200)
        db.commit()

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["totales"]["precio_cambiado"] == 1

    def test_un_producto_inactivo_no_aparece(self, db):
        p = _producto(db, "Borrado", 3000.0, None)
        p.activo = False
        db.commit()

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["totales"]["total"] == 0

    def test_los_totales_incluyen_los_productos_del_grupo(self, db):
        a = _producto(db, "Ades 1L Manzana", 2500.0, None)
        b = _producto(db, "Ades 1L Naranja", 2500.0, None)
        for p in (a, b):
            p.grupo_etiqueta = "ades-1l"
        db.commit()

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        # Una sola etiqueta para el grupo, pero dos productos.
        assert data["totales"]["sin_etiqueta"] == 1
        assert data["totales"]["productos"] == 2
        assert sorted(data["sin_etiqueta"][0]["ids"]) == sorted([a.id, b.id])

    def test_ordena_los_cambios_por_magnitud(self, db):
        _producto(db, "Subio Poco", 3100.0, 3000.0)
        _producto(db, "Subio Mucho", 5000.0, 3000.0)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["precio_cambiado"][0]["nombre"].lower() == "subio mucho"
