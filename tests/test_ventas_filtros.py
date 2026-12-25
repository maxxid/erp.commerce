"""La pantalla de Ventas filtra en el servidor.

Antes traía las últimas 50 y filtraba en el navegador: buscar una venta de la
semana pasada devolvía "sin resultados" aunque existiera.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.models import Cliente
from app.models.factura_electronica import FacturaElectronica
from app.routers import dashboard, ventas as router_ventas
from tests.test_ventas_del_dia import _hoy_ar, _listar, _usuario, _venta, db  # noqa: F401


def _resumen(db, **f):
    return router_ventas.resumen(db=db, user=_usuario(db), **f).data


def _factura(db, venta, estado):
    db.add(FacturaElectronica(venta_id=venta.id, venta_numero=venta.numero, estado=estado))
    db.commit()


def test_encuentra_una_venta_que_no_esta_entre_las_ultimas_50(db):
    ahora = datetime.now(timezone.utc)
    vieja = _venta(db, ahora - timedelta(days=9))
    vieja.medio_pago = "transferencia"
    for i in range(55):
        _venta(db, ahora - timedelta(minutes=i))

    resp = _listar(db, medio_pago="transferencia")
    assert [v["id"] for v in resp.data] == [vieja.id]

    # Y las páginas recorren todas sin repetir ni saltear.
    ids = [v["id"] for p in (1, 2) for v in _listar(db, page=p).data]
    assert len(ids) == len(set(ids)) == 56


@pytest.mark.parametrize("texto", ["V00001", "#1", "perez", "30712", "4.700,50", "4700,50"])
def test_busca_por_ticket_cliente_cuit_e_importe(db, texto):
    v = _venta(db, datetime.now(timezone.utc))
    otra = _venta(db, datetime.now(timezone.utc))
    c = Cliente(nombre="Juan Perez")
    db.add(c)
    db.flush()
    v.cliente_id, v.comprador_cuit, v.total = c.id, "30712223334", 4700.5
    db.commit()

    ids = [x["id"] for x in _listar(db, buscar=texto).data]
    assert ids == [v.id]
    assert otra.id not in ids


def test_los_comodines_se_buscan_como_texto(db):
    _venta(db, datetime.now(timezone.utc))
    assert _listar(db, buscar="%").total == 0
    assert _listar(db, buscar="_").total == 0


def test_filtro_de_factura_y_estado_en_cada_venta(db):
    ahora = datetime.now(timezone.utc)
    emitida, rechazada, sin = (_venta(db, ahora) for _ in range(3))
    _factura(db, emitida, "emitida")
    # Un reintento rechazado posterior no tapa la que ya se emitió.
    _factura(db, emitida, "rechazada")
    _factura(db, rechazada, "rechazada")

    assert [v["id"] for v in _listar(db, factura="emitida").data] == [emitida.id]
    assert [v["id"] for v in _listar(db, factura="pendiente").data] == [rechazada.id]
    assert [v["id"] for v in _listar(db, factura="sin_factura").data] == [sin.id]
    por_id = {v["id"]: v["factura"] for v in _listar(db).data}
    assert por_id[emitida.id]["estado"] == "emitida"
    assert por_id[sin.id] is None


def test_el_resumen_suma_solo_lo_cobrado(db):
    ahora = datetime.now(timezone.utc)
    _venta(db, ahora)
    _venta(db, ahora)
    _venta(db, ahora).estado = "anulada"
    _venta(db, ahora).estado = "pendiente"
    _venta(db, ahora - timedelta(days=3))
    db.commit()

    assert _resumen(db, fecha_desde=_hoy_ar()) == {
        "cantidad": 4, "cobradas": 2, "importe": 200.0, "pendientes": 1, "anuladas": 1,
    }
    assert _resumen(db, estado="anulada")["importe"] == 0


def test_inicio_recibe_lo_cobrado_hoy_por_medio(db):
    """El front mostraba efectivo_hoy y transferencia_hoy, que nadie mandaba: siempre $0."""
    ahora = datetime.now(timezone.utc)
    _venta(db, ahora)
    _venta(db, ahora)
    _venta(db, ahora).medio_pago = "transferencia"
    db.commit()

    data = dashboard.resumen(db=db, user=_usuario(db)).data
    assert data["medios_hoy"] == [
        {"medio": "efectivo", "total": 200.0, "cantidad": 2},
        {"medio": "transferencia", "total": 100.0, "cantidad": 1},
    ]
    assert data["cant_sin_stock"] == 0


def test_exporta_a_excel_las_ventas_con_productos_y_respeta_los_filtros(db, monkeypatch):
    """Daba 500 con cualquier venta que tuviera productos."""
    from openpyxl import load_workbook

    from app.models.producto import Producto
    from app.models.venta import VentaItem

    prod = Producto(codigo_barras="779000000001", nombre="Yerba 1kg", precio_venta=100)
    db.add(prod)
    db.flush()
    v = _venta(db, datetime.now(timezone.utc))
    _venta(db, datetime.now(timezone.utc)).medio_pago = "debito"
    db.add(VentaItem(venta_id=v.id, producto_id=prod.id, cantidad=1, precio_unitario=100, subtotal=100))
    db.commit()

    # Se recibe el archivo directo: leer la respuesta necesita un loop, que en
    # Windows abre un socket y la suite no deja usar la red.
    monkeypatch.setattr("fastapi.responses.StreamingResponse", lambda buf, **_: buf)
    archivo = router_ventas.exportar_ventas(
        db=db, user=_usuario(db), estado=None, cliente_id=None,
        fecha_desde=None, fecha_hasta=None, medio_pago="efectivo",
    )
    hoja = load_workbook(archivo).active
    celdas = [str(c) for fila in hoja.iter_rows(values_only=True) for c in fila]
    assert v.numero in celdas
    assert any("Yerba 1kg" in c for c in celdas)
    assert "V00002" not in celdas
    # La hora sale en horario argentino, no en UTC.
    assert (v.fecha - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M") in celdas
