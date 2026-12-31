"""Tests de ofertas activas en la bandeja de etiquetas."""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models as _m  # noqa: F401
from app.database import Base
from app.models.oferta import Oferta
from app.models.producto import Producto
from app.schemas.etiquetas import MarcarImpresoRequest
from app.services import etiquetas_pdf, etiquetas_service

UTC = timezone.utc


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def _producto(db, nombre, precio_venta, precio_etiqueta=None, **kw):
    p = Producto(
        codigo_barras=f"7790{uuid.uuid4().int % 10**9:09d}",
        nombre=nombre,
        precio_venta=precio_venta,
        precio_etiqueta=precio_etiqueta,
        activo=True,
        stock_actual=10,
        **kw,
    )
    db.add(p)
    db.flush()
    return p


def _oferta(db, producto, tipo="porcentaje", valor=20, activo=True, dias_fin=10):
    ahora = datetime.now(UTC)
    o = Oferta(
        producto_id=producto.id,
        tipo=tipo,
        valor=valor,
        activo=activo,
        fecha_inicio=ahora - timedelta(days=1),
        fecha_fin=ahora + timedelta(days=dias_fin),
    )
    db.add(o)
    db.commit()
    return o


class TestOfertasEnBandeja:
    def test_oferta_activa_aparece_en_ofertas(self, db):
        p = _producto(db, "Galletitas", 2000.0, 2000.0)
        _oferta(db, p, "porcentaje", 20)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["totales"]["ofertas"] == 1
        fila = data["ofertas"][0]
        assert fila["nombre"] == "Galletitas"
        assert fila["precio_venta"] == 2000.0
        assert fila["precio_oferta"] == 1600.0
        assert fila["oferta_texto"] == "-20%"

    def test_oferta_activa_saca_el_producto_de_los_grupos_normales(self, db):
        p = _producto(db, "Gaseosa", 2500.0, 2000.0)
        _oferta(db, p, "porcentaje", 20)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["totales"]["precio_cambiado"] == 0
        assert data["totales"]["sin_etiqueta"] == 0
        assert data["totales"]["total"] == 1
        assert [f["nombre"] for f in data["ofertas"]] == ["Gaseosa"]

    def test_oferta_vencida_o_inactiva_no_aparece(self, db):
        vencida = _producto(db, "Vencida", 2000.0, 2000.0)
        _oferta(db, vencida, "porcentaje", 20, dias_fin=-1)
        inactiva = _producto(db, "Inactiva", 2000.0, 2000.0)
        _oferta(db, inactiva, "porcentaje", 20, activo=False)
        sin_oferta = _producto(db, "Sin oferta", 2000.0, 2000.0)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert data["ofertas"] == []
        assert data["totales"]["total"] == 0
        assert sin_oferta.id not in {f["id"] for f in data["ofertas"]}

    def test_oferta_en_grupo_sin_etiqueta_propia_no_aparece(self, db):
        en_grupo = _producto(db, "Ades Manzana", 2000.0, 2000.0, grupo_etiqueta="Ades 1 L")
        _oferta(db, en_grupo, "porcentaje", 20)
        propia = _producto(db, "Ades Naranja", 2000.0, 2000.0, grupo_etiqueta="Ades 1 L", etiqueta_propia=True)
        _oferta(db, propia, "porcentaje", 20)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)

        assert [f["nombre"] for f in data["ofertas"]] == ["Ades Naranja"]

    def test_texto_y_precio_para_monto_fijo_y_2x1(self, db):
        fijo = _producto(db, "Fijo", 2000.0, 2000.0)
        _oferta(db, fijo, "monto_fijo", 500)
        dosxuno = _producto(db, "Dos por uno", 2000.0, 2000.0)
        _oferta(db, dosxuno, "2x1", 0)

        data = etiquetas_service.obtener_pendientes_etiquetado(db)
        por_nombre = {f["nombre"]: f for f in data["ofertas"]}

        assert por_nombre["Fijo"]["precio_oferta"] == 1500.0
        assert por_nombre["Fijo"]["oferta_texto"] == "-$500"
        assert por_nombre["Dos por uno"]["precio_oferta"] == 1000.0
        assert por_nombre["Dos por uno"]["oferta_texto"] == "2x1"


class TestMarcarImpresoConOfertas:
    def test_marcar_auto_limpia_la_oferta(self, db):
        p = _producto(db, "Gaseosa", 2500.0, 2000.0)
        _oferta(db, p, "porcentaje", 20)

        marcados = etiquetas_service.marcar_como_impreso(db, [p.id], tipo="auto")

        db.refresh(p)
        assert marcados == 1
        assert p.precio_etiqueta == 2500.0
        assert p.precio_oferta_etiqueta == 2000.0
        assert etiquetas_service.obtener_pendientes_etiquetado(db)["totales"]["total"] == 0

    def test_marcar_normal_no_limpia_la_oferta(self, db):
        p = _producto(db, "Gaseosa", 2500.0, 2000.0)
        _oferta(db, p, "porcentaje", 20)

        etiquetas_service.marcar_como_impreso(db, [p.id])

        db.refresh(p)
        data = etiquetas_service.obtener_pendientes_etiquetado(db)
        assert p.precio_etiqueta == 2500.0
        assert p.precio_oferta_etiqueta is None
        assert data["totales"]["precio_cambiado"] == 0
        assert data["totales"]["ofertas"] == 1

    def test_cambio_de_oferta_vuelve_a_pedir_etiqueta(self, db):
        p = _producto(db, "Gaseosa", 2000.0, 2000.0)
        oferta = _oferta(db, p, "porcentaje", 20)
        etiquetas_service.marcar_como_impreso(db, [p.id], tipo="auto")
        assert etiquetas_service.obtener_pendientes_etiquetado(db)["totales"]["ofertas"] == 0

        oferta.valor = 10
        db.commit()

        data = etiquetas_service.obtener_pendientes_etiquetado(db)
        assert data["totales"]["ofertas"] == 1
        assert data["ofertas"][0]["precio_oferta"] == 1800.0
        assert data["ofertas"][0]["oferta_texto"] == "-10%"

    def test_marcar_auto_sin_oferta_solo_marca_el_precio(self, db):
        p = _producto(db, "Comun", 2000.0, 1800.0)

        etiquetas_service.marcar_como_impreso(db, [p.id], tipo="auto")

        db.refresh(p)
        assert p.precio_etiqueta == 2000.0
        assert p.precio_oferta_etiqueta is None

    def test_schema_default_normal(self):
        req = MarcarImpresoRequest(productos_ids=[1, 2], tamano="70x35")
        assert req.tipo == "normal"


class TestPdfConOfertasAuto:
    def _capturar(self, monkeypatch):
        llamadas = []
        monkeypatch.setattr(etiquetas_pdf, "_dibujar_etiqueta", lambda c, x, y, w, h, p, d: llamadas.append(("completa", p.id)))
        monkeypatch.setattr(etiquetas_pdf, "_dibujar_etiqueta_sencilla", lambda c, x, y, w, h, p, d: llamadas.append(("sencilla", p.id)))
        monkeypatch.setattr(etiquetas_pdf, "_dibujar_etiqueta_oferta", lambda c, x, y, w, h, p, d: llamadas.append(("oferta", p.id)))
        return llamadas

    def _generar(self, modelo, ofertas_auto):
        productos = [
            SimpleNamespace(id=1, precio_oferta=None),
            SimpleNamespace(id=2, precio_oferta=1600.0),
        ]
        etiquetas_pdf.generar_etiquetas_pdf(
            productos=productos, tamano="70x35", borderless=True,
            descripciones_editadas={}, modelo=modelo, ofertas_auto=ofertas_auto,
        )

    def test_ofertas_auto_usa_oferta_para_la_oferta_y_completa_para_el_resto(self, monkeypatch):
        pytest.importorskip("reportlab")
        llamadas = self._capturar(monkeypatch)
        self._generar("completa", True)
        assert llamadas == [("completa", 1), ("oferta", 2)]

    def test_ofertas_auto_con_modelo_sencilla(self, monkeypatch):
        pytest.importorskip("reportlab")
        llamadas = self._capturar(monkeypatch)
        self._generar("sencilla", True)
        assert llamadas == [("sencilla", 1), ("oferta", 2)]

    def test_sin_ofertas_auto_respeta_el_modelo_pedido(self, monkeypatch):
        pytest.importorskip("reportlab")
        llamadas = self._capturar(monkeypatch)
        self._generar("completa", False)
        assert llamadas == [("completa", 1), ("completa", 2)]

    def test_modelo_oferta_explicito_sigue_funcionando(self, monkeypatch):
        pytest.importorskip("reportlab")
        llamadas = self._capturar(monkeypatch)
        self._generar("oferta", False)
        assert llamadas == [("completa", 1), ("oferta", 2)]
