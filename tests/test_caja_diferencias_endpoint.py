"""Tests del endpoint de diferencias de arqueo.

Se llama al router directo, como el resto de la suite: los `Query()` por defecto
solo los resuelve FastAPI y el conftest bloquea los sockets que necesita un
TestClient.

Lo que importa del contrato: fechas locales argentinas (el router las corre +3h
hacia UTC), el agrupado por sesión y el error claro con una fecha mal escrita.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Usuario, Sucursal
import app.models as _m  # noqa: F401
from app.database import Base as _Base
from app.services import caja_service as cs
from app.routers import caja as router_caja


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    _Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        session.add(Sucursal(id=1, nombre="Principal"))
        session.flush()
        session.add(Usuario(
            username=f"dif_{uuid.uuid4().hex[:8]}", nombre="Cajero",
            password_hash="x", rol="admin", activo=True,
        ))
        session.commit()
        yield session
    finally:
        session.close()


def _usuario(db):
    return db.query(Usuario).first()


def _sembrar_cierre(db, contado=54500.0):
    user_id = _usuario(db).id
    cs.abrir_caja(db, 20000.0, user_id)
    cs.registrar_ingreso(
        db, 30000.0, "Venta efectivo", user_id,
        referencia_tipo="venta", medio_pago="efectivo",
    )
    cs.cerrar_metodo(db, "efectivo", contado, user_id)
    cs.cerrar_todo(db, user_id)


def test_devuelve_el_sobrante_por_sesion(db):
    _sembrar_cierre(db)

    resp = router_caja.diferencias_arqueo(
        fecha_inicio=None, fecha_fin=None, db=db, user=_usuario(db),
    )

    data = resp.data
    assert data["totales"]["sobrante"] == 4500.0
    assert data["totales"]["sesiones"] == 1
    assert data["sesiones"][0]["por_medio"][0]["medio_pago"] == "efectivo"
    assert data["sesiones"][0]["por_medio"][0]["diferencia"] == 4500.0


def test_filtra_con_fechas_locales(db):
    _sembrar_cierre(db)

    hoy = datetime.now().date().isoformat()
    resp = router_caja.diferencias_arqueo(
        fecha_inicio=hoy, fecha_fin=hoy, db=db, user=_usuario(db),
    )
    assert resp.data["totales"]["sesiones"] == 1

    viejo = (datetime.now() - timedelta(days=40)).date().isoformat()
    resp2 = router_caja.diferencias_arqueo(
        fecha_inicio=viejo, fecha_fin=viejo, db=db, user=_usuario(db),
    )
    assert resp2.data["totales"]["sesiones"] == 0


def test_la_ventana_incluye_la_noche_argentina(db):
    """Un cierre a las 22:00 AR de hoy es 01:00 UTC de mañana en la DB."""
    _sembrar_cierre(db)
    cierre = (
        db.query(_m.MovimientoCaja)
        .filter(_m.MovimientoCaja.tipo == "cierre")
        .one()
    )
    hoy_ar = datetime.now().date()
    manana = hoy_ar + timedelta(days=1)
    cierre.created_at = datetime(manana.year, manana.month, manana.day, 1, 0)
    db.commit()

    resp = router_caja.diferencias_arqueo(
        fecha_inicio=hoy_ar.isoformat(), fecha_fin=hoy_ar.isoformat(),
        db=db, user=_usuario(db),
    )

    assert resp.data["totales"]["sesiones"] == 1


def test_fecha_invalida_es_400(db):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        router_caja.diferencias_arqueo(
            fecha_inicio="29-11-2026", fecha_fin=None, db=db, user=_usuario(db),
        )

    assert exc.value.status_code == 400
    assert "YYYY-MM-DD" in exc.value.detail
