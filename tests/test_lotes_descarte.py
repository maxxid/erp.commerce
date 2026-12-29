"""Descarte de lote: dar de baja stock vencido en un paso y dejar auditoría."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models as _m  # noqa: F401  registra todos los modelos en Base.metadata
from app.database import Base as _Base
from app.models.movimiento_stock import MovimientoStock
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.services import lote_service


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    _Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def user(db):
    u = Usuario(username="admin", password_hash="x", nombre="Admin", rol="admin")
    db.add(u)
    db.commit()
    return u


def _producto(db, nombre="Yerba"):
    p = Producto(codigo_barras="7799999000011", nombre=nombre, stock_actual=0, activo=True)
    db.add(p)
    db.commit()
    return p


def test_descartar_lote_con_stock_lo_pone_en_cero_y_registra_movimiento(db, user):
    p = _producto(db)
    lote = lote_service.crear_lote(
        db, p.id, codigo_lote="L-VENCIDO", cantidad=10,
        fecha_vencimiento=datetime.now(timezone.utc) - timedelta(days=3),
    )
    otro = lote_service.crear_lote(db, p.id, codigo_lote="L-BUENO", cantidad=4)
    assert db.get(Producto, p.id).stock_actual == 14

    res = lote_service.descartar_lote(db, lote.id, user.id, motivo="Vencimiento")

    assert res.cantidad_actual == 0
    assert res.activo is False
    assert db.get(Producto, p.id).stock_actual == 4
    assert db.get(type(otro), otro.id).cantidad_actual == 4
    mov = db.query(MovimientoStock).filter(MovimientoStock.lote_id == lote.id).one()
    assert mov.tipo == "ajuste"
    assert mov.cantidad == 10
    assert mov.stock_anterior == 14
    assert mov.stock_resultante == 4
    assert mov.referencia_tipo == "descarte_lote"
    assert mov.referencia_id == lote.id
    assert mov.usuario_id == user.id
    assert "Vencimiento" in (mov.notas or "")


def test_descartar_lote_sin_stock_solo_lo_desactiva(db, user):
    p = _producto(db)
    lote = lote_service.crear_lote(db, p.id, codigo_lote="L-CERO", cantidad=0)

    res = lote_service.descartar_lote(db, lote.id, user.id)

    assert res.activo is False
    assert db.query(MovimientoStock).filter(MovimientoStock.lote_id == lote.id).count() == 0


def test_descartar_lote_bloquea_si_el_producto_esta_en_revision(db, user):
    p = _producto(db)
    lote = lote_service.crear_lote(db, p.id, cantidad=5)
    p.flag_revision_stock = True
    db.commit()

    with pytest.raises(ValueError, match="revisión de stock"):
        lote_service.descartar_lote(db, lote.id, user.id)

    db.refresh(lote)
    assert lote.activo is True
    assert lote.cantidad_actual == 5
