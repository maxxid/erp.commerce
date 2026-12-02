"""Tests del monto de referencia entre cierre y apertura, y de las diferencias.

El cierre total guardaba en `saldo_efectivo` el efectivo **esperado** por el
sistema. La apertura siguiente usa ese número como sugerencia de "Conté en el
cajón", así que si el cajón tenía $54.500 y el sistema esperaba $50.000, la
jornada siguiente arrancaba pidiendo $50.000 y los $4.500 quedaban invisibles
para siempre. Lo que quedó físicamente es lo que se contó en el arqueo.

Las diferencias esperado/contado se informan aparte: es el dinero que se cobró
sin cargar (sobrante) o una venta cargada con otro medio (diferencia repartida).
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Usuario, Sucursal
import app.models as _m  # noqa: F401  registra todos los modelos en Base.metadata
from app.database import Base as _Base
from app.services import caja_service as cs

UTC = timezone.utc


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    _Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        sufijo = uuid.uuid4().hex[:8]
        session.add(Sucursal(id=1, nombre="Principal"))
        session.flush()
        session.add(Usuario(
            username=f"saldo_{sufijo}", nombre="Cajero", password_hash="x",
            rol="admin", activo=True,
        ))
        session.commit()
        yield session
    finally:
        session.close()


def _user_id(db):
    return db.query(Usuario).first().id


def _abrir(db, monto=20000.0, saldos_cuentas=None, hace_dias=0):
    apertura = cs.abrir_caja(
        db, monto, _user_id(db), monto_retiro=0.0, saldos_cuentas=saldos_cuentas or {},
    )
    if hace_dias:
        apertura.created_at = datetime.now(UTC) - timedelta(days=hace_dias)
        db.commit()
    return apertura


def _vender(db, monto, medio="efectivo"):
    return cs.registrar_ingreso(
        db, monto, f"Venta {medio}", _user_id(db),
        referencia_tipo="venta", medio_pago=medio,
    )


def _ultimo_cierre(db):
    return (
        db.query(_m.MovimientoCaja)
        .filter(_m.MovimientoCaja.tipo == "cierre")
        .order_by(_m.MovimientoCaja.id.desc())
        .first()
    )


def _fila(arqueo, medio):
    return next(f for f in arqueo["por_medio"] if f["medio_pago"] == medio)


class TestEfectivoQueQuedaEnElCajon:
    """Lo que se abre al día siguiente es lo contado, no lo esperado."""

    def test_el_cierre_guarda_lo_contado_y_no_lo_esperado(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")  # esperado de cajón: 50000

        # El operador contó 54500: hay 4500 de más (una venta sin cargar).
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        cierre = _ultimo_cierre(db)
        assert cierre.monto_esperado == 50000.0
        assert cierre.saldo_efectivo == 54500.0

    def test_la_apertura_siguiente_sugiere_lo_contado(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        ultimo = cs.obtener_ultimo_cierre(db)
        assert ultimo["saldo_efectivo"] == 54500.0

    def test_sin_arqueo_de_efectivo_se_usa_el_esperado(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_todo(db, _user_id(db))

        cierre = _ultimo_cierre(db)
        assert cierre.saldo_efectivo == 50000.0
        assert cs.obtener_ultimo_cierre(db)["saldo_efectivo"] == 50000.0

    def test_el_cierre_automatico_tambien_usa_lo_contado(self, db):
        from app.services import config_service

        # El auto-cierre se apaga para poder arquear el cajón de la jornada que
        # quedó abierta de ayer; después el cambio de día la cierra sola.
        config_service.set_config(db, "caja_cierre_automatico", "false")
        _abrir(db, monto=20000.0, hace_dias=1)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))

        cs.cerrar_sesion_anterior_automaticamente(db, force=True)

        assert cs.obtener_ultimo_cierre(db)["saldo_efectivo"] == 54500.0

    def test_la_extraccion_posterior_al_conteo_descuenta_el_cajon(self, db):
        _abrir(db, monto=20000.0, hace_dias=1)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_sesion_anterior_automaticamente(db)
        cierre = _ultimo_cierre(db)

        # Se cuenta el cajón y después el dueño se lleva parte de la plata.
        cs.cerrar_metodo_sesion(db, cierre.id, "efectivo", 50000.0, _user_id(db))
        cs.registrar_retiro_cierre(
            db, 25000.0, "Retiro del dueño", _user_id(db), cierre_id=cierre.id
        )

        # Quedan 25000 físicos: es lo que la apertura siguiente debe sugerir.
        assert cierre.saldo_efectivo == 25000.0
        assert cs.obtener_ultimo_cierre(db)["saldo_efectivo"] == 25000.0

    def test_un_cierre_viejo_con_el_saldo_mal_no_arrastra_el_error(self, db):
        """Los cierres previos al fix guardaban el esperado: se deriva lo contado."""
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        # Se simula la fila vieja: la columna quedó con el esperado.
        cierre = _ultimo_cierre(db)
        cierre.saldo_efectivo = 50000.0
        db.commit()

        assert cs.obtener_ultimo_cierre(db)["saldo_efectivo"] == 54500.0

    def test_las_cuentas_digitales_no_se_mezclan_con_el_cajon(self, db):
        _abrir(db, monto=20000.0, saldos_cuentas={"smartpoint": 5000.0})
        _vender(db, 30000.0, "efectivo")
        _vender(db, 4000.0, "smartpoint")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_metodo(db, "smartpoint", 9000.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        ultimo = cs.obtener_ultimo_cierre(db)
        assert ultimo["saldo_efectivo"] == 54500.0


class TestDiferenciasDeArqueo:
    """Lo que se contó de más o de menos, por sesión y por medio."""

    def test_el_sobrante_de_efectivo_queda_registrado(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        data = cs.obtener_diferencias_arqueo(db)
        session = data["sesiones"][0]
        efectivo = next(f for f in session["por_medio"] if f["medio_pago"] == "efectivo")

        assert efectivo["esperado"] == 50000.0
        assert efectivo["contado"] == 54500.0
        assert efectivo["diferencia"] == 4500.0
        assert session["sobrante"] == 4500.0
        assert session["faltante"] == 0.0
        assert session["repartida"] is False

    def test_una_diferencia_repartida_no_es_plata_perdida(self, db):
        """Cobró por débito y lo cargó en efectivo: el total cuadra."""
        _abrir(db, monto=20000.0)
        _vender(db, 10000.0, "debito")
        cs.cerrar_metodo(db, "efectivo", 24500.0, _user_id(db))
        cs.cerrar_metodo(db, "debito", 5500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        session = cs.obtener_diferencias_arqueo(db)["sesiones"][0]

        assert abs(session["diferencia"]) <= 0.01
        assert session["repartida"] is True
        assert session["sobrante"] == 4500.0
        assert session["faltante"] == 4500.0

    def test_los_totales_suman_todas_las_sesiones(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        _abrir(db, monto=54500.0)
        _vender(db, 10000.0, "efectivo")  # esperado: 64500
        cs.cerrar_metodo(db, "efectivo", 69000.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        totales = cs.obtener_diferencias_arqueo(db)["totales"]

        assert totales["sesiones"] == 2
        assert totales["sobrante"] == 9000.0
        assert totales["faltante"] == 0.0
        assert totales["diferencia"] == 9000.0
        assert totales["sesiones_con_diferencia"] == 2

    def test_un_cierre_sin_diferencias_no_aparece_como_alerta(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 50000.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        data = cs.obtener_diferencias_arqueo(db)

        assert data["totales"]["sobrante"] == 0.0
        assert data["totales"]["faltante"] == 0.0
        assert data["totales"]["sesiones_con_diferencia"] == 0

    def test_un_medio_sin_contar_no_inventa_diferencia(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 10000.0, "debito")
        _vender(db, 30000.0, "efectivo")
        # Solo se cuenta efectivo: débito queda sin arquear.
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        session = cs.obtener_diferencias_arqueo(db)["sesiones"][0]

        assert [f["medio_pago"] for f in session["por_medio"]] == ["efectivo"]
        assert session["diferencia"] == 4500.0

    def test_el_rango_de_fechas_filtra_por_cierre(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))
        cierre_viejo = cs.cerrar_todo(db, _user_id(db))[0]
        cierre_viejo.created_at = datetime.now(UTC) - timedelta(days=10)
        db.commit()

        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 50000.0, _user_id(db))
        cs.cerrar_todo(db, _user_id(db))

        desde = datetime.now(UTC) - timedelta(days=1)
        data = cs.obtener_diferencias_arqueo(db, desde=desde)

        assert data["totales"]["sesiones"] == 1
        assert data["totales"]["diferencia"] == 0.0

    def test_una_sesion_sin_cierre_no_entra(self, db):
        _abrir(db, monto=20000.0)
        _vender(db, 30000.0, "efectivo")
        cs.cerrar_metodo(db, "efectivo", 54500.0, _user_id(db))

        # Todavía abierta: no hay cierre que medir.
        assert cs.obtener_diferencias_arqueo(db)["totales"]["sesiones"] == 0
