"""Cobro con MercadoPago: qué se le manda a MP y cuándo se confirma la venta.

MP se reemplaza por un doble en memoria con los estados de la Orders API
(created → processed | canceled | expired).
"""

import re
import threading

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.auth.dependencies import get_current_user
from app.database import Base, get_db
from app.models import Categoria, OrdenMercadoPago, Producto, Sucursal, Usuario, Venta, VentaItem
from app.models.movimiento_caja import MovimientoCaja
from app.models.movimiento_stock import MovimientoStock
from app.routers import pagos
from app.services import caja_service, config_service, mercadopago_service as mp, venta_service


class Respuesta:
    def __init__(self, status, data):
        self.status_code, self._data, self.text = status, data, str(data)

    def json(self):
        return self._data


class FalsoMP:
    def __init__(self):
        self.ordenes, self.pedidos = {}, []
        self.cuenta = {"id": 1, "nickname": "KIOSCOREAL", "tags": ["normal"]}
        self.caido = False

    def request(self, metodo, url, headers=None, json=None, params=None, timeout=None):
        import requests
        if self.caido:
            raise requests.ConnectionError("sin red")
        ruta = url.replace("https://api.mercadopago.com", "")
        self.pedidos.append((metodo, ruta, json))
        if ruta == "/users/me":
            return Respuesta(200, self.cuenta)
        if ruta == "/v2/pos":
            return Respuesta(200, {"data": [{"external_id": "CAJA001", "status": "active"}]})
        if ruta.endswith("/stores"):
            return Respuesta(201, {"id": 55, "external_id": json["external_id"]})
        if (metodo, ruta) == ("POST", "/v1/orders"):
            oid = f"ORD{len(self.ordenes) + 1}"
            self.ordenes[oid] = {**json, "id": oid, "status": "created", "type_response": {"qr_data": f"QR-{oid}"}}
            return Respuesta(201, self.ordenes[oid])
        m = re.fullmatch(r"/v1/orders/(\w+)(/cancel)?", ruta)
        orden = self.ordenes.get(m.group(1)) if m else None
        if not orden:
            return Respuesta(404, {"errors": [{"code": "not_found", "message": "no existe"}]})
        if m.group(2):
            if orden["status"] != "created":
                return Respuesta(409, {"errors": [{"code": "conflict", "message": "no cancelable"}]})
            orden["status"] = "canceled"
        return Respuesta(200, orden)

    def pagar(self, oid):
        self.ordenes[oid]["status"] = "processed"


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """Reemplaza al de conftest: TestClient abre un socket local en Windows.

    La red sigue cortada donde importa: toda salida a MP pasa por requests.
    """
    import requests

    def bloqueado(*a, **k):
        raise RuntimeError("Los tests no pueden hacer red.")
    monkeypatch.setattr(requests, "request", bloqueado)
    monkeypatch.setattr(requests.Session, "request", bloqueado)


@pytest.fixture
def falso(monkeypatch, sin_red):
    import requests
    f = FalsoMP()
    monkeypatch.setattr(requests, "request", f.request)
    mp._cuentas.clear()
    return f


@pytest.fixture
def Sesion(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'mp.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


@pytest.fixture
def db(Sesion):
    s = Sesion()
    s.add_all([Sucursal(id=1, nombre="Principal"), Categoria(id=1, nombre="Almacén")])
    s.flush()
    s.add(Usuario(id=1, username="caja", nombre="Cajero", password_hash="x", rol="admin", activo=True))
    s.add(Producto(id=1, codigo_barras="779", nombre="Fideos", categoria_id=1, precio_venta=1350.0, precio_costo=900.0, stock_actual=10))
    s.commit()
    for clave, valor in {
        "mercadopago_enabled": "true", "mercadopago_access_token": "tok",
        "mercadopago_external_pos_id": "CAJA001", "factura_auto_mercadopago_qr": "false",
        "factura_auto_mercadopago_pos": "false",
    }.items():
        config_service.set_config(s, clave, valor)
    caja_service.abrir_caja(s, 1000.0, 1)
    yield s
    s.close()


@pytest.fixture
def cliente(db, Sesion, falso):
    app = FastAPI()
    app.include_router(pagos.router)

    def _db():
        s = Sesion()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: Usuario(id=1, username="caja", rol="admin")
    return TestClient(app, raise_server_exceptions=False)


def nueva_venta(db, total=1350.0):
    v = Venta(numero=f"V-{db.query(Venta).count() + 1}", usuario_id=1, sucursal_id=1, subtotal=total, total=total, estado="pendiente")
    v.items.append(VentaItem(producto_id=1, cantidad=1, precio_unitario=total, subtotal=total))
    db.add(v)
    db.commit()
    return v.id


def crear(cliente, venta_id, **extra):
    return cliente.post("/api/pagos/mercadopago/crear-orden", json={"venta_id": venta_id, **extra})


def avisar(cliente, oid, venta_id=1):
    return cliente.post(
        f"/api/pagos/mercadopago/webhook?data.id={oid}&type=order",
        json={"action": "order.processed", "data": {"id": oid, "external_reference": f"venta_{venta_id}", "status": "processed"}},
    )


def venta(db, venta_id):
    db.expire_all()
    return db.get(Venta, venta_id)


def ingresos(db, venta_id):
    return db.query(MovimientoCaja).filter_by(referencia_tipo="venta", referencia_id=venta_id).count()


class TestLoQueSeEnvia:
    @pytest.mark.parametrize("valor,esperado", [(1350.0, "1350.00"), (0.1 + 0.2, "0.30"), (1234.5, "1234.50"), (10.005, "10.01")])
    def test_montos_con_dos_decimales(self, valor, esperado):
        assert mp.monto_mp(valor) == esperado

    def test_orden_dinamica(self, cliente, db, falso):
        r = crear(cliente, nueva_venta(db)).json()
        o = falso.ordenes[r["order_id"]]
        assert r["success"] and r["qr_data"] and r["monto"] == 1350.0
        assert o["config"]["qr"] == {"external_pos_id": "CAJA001", "mode": "dynamic"}
        assert o["total_amount"] == o["transactions"]["payments"][0]["amount"] == o["items"][0]["unit_price"] == "1350.00"

    def test_hibrido_carga_tambien_el_qr_fijo(self, cliente, db, falso):
        config_service.set_config(db, "mercadopago_qr_fijo_modo", "hibrido")
        r = crear(cliente, nueva_venta(db)).json()
        assert falso.ordenes[r["order_id"]]["config"]["qr"]["mode"] == "hybrid"

    def test_descuento_se_cobra_y_se_registra(self, cliente, db, falso):
        vid = nueva_venta(db)
        r = crear(cliente, vid, descuento=350).json()
        assert falso.ordenes[r["order_id"]]["total_amount"] == "1000.00"
        falso.pagar(r["order_id"])
        cliente.get(f"/api/pagos/mercadopago/venta/{vid}")
        assert (venta(db, vid).descuento, venta(db, vid).total) == (350.0, 1000.0)

    def test_descuento_invalido(self, cliente, db):
        assert crear(cliente, nueva_venta(db), descuento=1350).status_code == 400

    def test_referencia_unica_y_cancela_el_qr_anterior(self, cliente, db, falso):
        vid = nueva_venta(db)
        a, b = crear(cliente, vid).json(), crear(cliente, vid).json()
        assert falso.ordenes[a["order_id"]]["status"] == "canceled"
        assert falso.ordenes[a["order_id"]]["external_reference"] != falso.ordenes[b["order_id"]]["external_reference"]

    def test_terminal_point(self, cliente, db, falso):
        vid = nueva_venta(db)
        ruta = "/api/pagos/mercadopago/crear-orden-pos"
        assert "terminal" in cliente.post(ruta, json={"venta_id": vid}).json()["detail"]
        config_service.set_config(db, "mercadopago_pos_id_smart", "NEWLAND_N950__N1")
        o = falso.ordenes[cliente.post(ruta, json={"venta_id": vid}).json()["order_id"]]
        assert o["type"] == "point" and o["config"] == {"point": {"terminal_id": "NEWLAND_N950__N1"}}

    def test_muestra_el_motivo_de_mp(self, cliente, db, falso, monkeypatch):
        import requests
        monkeypatch.setattr(requests, "request", lambda *a, **k: Respuesta(404, {"errors": [{"code": "pos_not_found", "message": "External POS id not found"}]}))
        assert "External POS id not found" in crear(cliente, nueva_venta(db)).json()["detail"]


class TestConfirmacion:
    def test_webhook_falso_no_confirma(self, cliente, db):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        assert avisar(cliente, "ORDFALSA", vid).json()["processed"] is False
        assert avisar(cliente, oid, vid).json()["processed"] is False
        assert venta(db, vid).estado == "pendiente"

    def test_webhook_real_confirma_una_sola_vez(self, cliente, db, falso):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        falso.pagar(oid)
        assert avisar(cliente, oid, vid).json()["processed"] is True
        avisar(cliente, oid, vid)
        assert venta(db, vid).medio_pago == "mercadopago_qr"
        assert ingresos(db, vid) == 1

    def test_avisos_simultaneos(self, cliente, db, falso):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        falso.pagar(oid)
        hilos = [threading.Thread(target=avisar, args=(cliente, oid, vid)) for _ in range(6)]
        [h.start() for h in hilos]
        [h.join() for h in hilos]
        assert ingresos(db, vid) == 1
        assert db.query(MovimientoStock).filter_by(referencia_tipo="venta", referencia_id=vid).count() == 1

    def test_sin_webhook_alcanza_la_consulta(self, cliente, db, falso):
        vid = nueva_venta(db)
        falso.pagar(crear(cliente, vid).json()["order_id"])
        assert cliente.get(f"/api/pagos/mercadopago/venta/{vid}").json()["registrada"]
        assert venta(db, vid).estado == "confirmada"

    def test_caja_cerrada_no_pierde_el_pago(self, cliente, db, falso, monkeypatch):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        falso.pagar(oid)
        monkeypatch.setattr(venta_service.caja_service, "caja_abierta", lambda *a: False)
        assert avisar(cliente, oid, vid).status_code == 503
        r = cliente.get(f"/api/pagos/mercadopago/venta/{vid}").json()
        assert r["cobrada"] and not r["registrada"] and "caja" in r["mensaje"]
        monkeypatch.undo()
        monkeypatch.setattr("requests.request", falso.request)
        assert avisar(cliente, oid, vid).json()["processed"] is True

    def test_fallo_a_mitad_no_se_reintenta(self, cliente, db, falso, monkeypatch):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        falso.pagar(oid)
        llamadas = []

        def romper(*a, **k):
            llamadas.append(1)
            raise RuntimeError("disco lleno")
        monkeypatch.setattr(venta_service, "confirmar_venta", romper)
        avisar(cliente, oid, vid)
        avisar(cliente, oid, vid)
        assert len(llamadas) == 1
        assert "No cobres de nuevo" in cliente.get(f"/api/pagos/mercadopago/venta/{vid}").json()["mensaje"]

    def test_pago_de_venta_ya_cobrada_queda_en_conflicto(self, cliente, db, falso):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        venta_service.confirmar_venta(db, venta(db, vid), "efectivo")
        falso.pagar(oid)
        avisar(cliente, oid, vid)
        assert db.query(OrdenMercadoPago).one().registro == "conflicto"
        assert venta(db, vid).medio_pago == "efectivo"

    def test_firma_invalida(self, cliente, db):
        config_service.set_config(db, "mercadopago_webhook_secret", "s3cret")
        assert avisar(cliente, "ORD1").status_code == 401


class TestCancelar:
    def test_cancela_en_mp(self, cliente, db, falso):
        vid = nueva_venta(db)
        oid = crear(cliente, vid).json()["order_id"]
        assert cliente.post(f"/api/pagos/mercadopago/venta/{vid}/cancelar").json()["estado"] == "canceled"
        assert falso.ordenes[oid]["status"] == "canceled"

    def test_si_ya_pago_registra(self, cliente, db, falso):
        vid = nueva_venta(db)
        falso.pagar(crear(cliente, vid).json()["order_id"])
        assert cliente.post(f"/api/pagos/mercadopago/venta/{vid}/cancelar").json()["registrada"]
        assert venta(db, vid).estado == "confirmada"

    def test_sin_conexion_avisa(self, cliente, db, falso):
        vid = nueva_venta(db)
        crear(cliente, vid)
        falso.caido = True
        assert cliente.post(f"/api/pagos/mercadopago/venta/{vid}/cancelar").status_code == 502


class TestDiagnostico:
    def test_detecta_cuenta_de_prueba(self, cliente, db, falso):
        falso.cuenta = {"id": 2, "nickname": "TESTUSER123", "tags": ["test_user"]}
        assert crear(cliente, nueva_venta(db)).json()["cuenta_prueba"] is True
        puntos = cliente.get("/api/pagos/mercadopago/diagnostico").json()["puntos"]
        assert puntos[0]["estado"] == "error" and "PRUEBA" in puntos[0]["titulo"]

    def test_cuenta_real(self, cliente, db):
        assert crear(cliente, nueva_venta(db)).json()["cuenta_prueba"] is False
        puntos = cliente.get("/api/pagos/mercadopago/diagnostico").json()["puntos"]
        assert [p["estado"] for p in puntos if p["titulo"] in ("Cuenta real", "Caja")] == ["ok", "ok"]

    def test_la_sucursal_se_crea_en_la_cuenta_del_token(self, cliente, db, falso):
        """Al cambiar de cuenta quedaba guardado el User ID anterior."""
        config_service.set_config(db, "mercadopago_user_id", "999")
        falso.cuenta = {"id": 777, "nickname": "KIOSCOREAL", "tags": ["normal"]}
        r = cliente.post("/api/pagos/mercadopago/crear-sucursal", json={"nombre": "Centro", "external_id": "SUC002"})
        assert r.json()["store_id"] == 55
        assert falso.pedidos[-1][:2] == ("POST", "/users/777/stores")
