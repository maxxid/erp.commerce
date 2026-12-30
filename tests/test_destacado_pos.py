"""Productos fijados primero en el POS (`destacado_pos`)."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models as _m  # noqa: F401  registra todos los modelos en Base.metadata
from app.database import Base as _Base
from app.models.producto import Producto
from app.schemas.producto import ProductoOut
from app.services import catalogo_local, producto_service


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    _Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    try:
        yield session
    finally:
        session.close()


def _crear(db, nombre="Coca Cola"):
    return producto_service.crear_producto(
        db, {"codigo_barras": "7799999000099", "nombre": nombre, "precio_venta": 2500}
    )


def test_destacado_pos_arranca_falso_y_se_puede_prender_y_apagar(db):
    p = _crear(db)
    assert p.destacado_pos is False

    producto_service.actualizar_producto(db, p, {"destacado_pos": True})
    assert db.get(Producto, p.id).destacado_pos is True

    producto_service.actualizar_producto(db, p, {"destacado_pos": False})
    assert db.get(Producto, p.id).destacado_pos is False


def test_producto_out_y_snapshot_local_incluyen_destacado_pos(db):
    p = _crear(db)
    p.destacado_pos = True
    db.commit()

    assert ProductoOut.model_validate(p).model_dump()["destacado_pos"] is True

    snap = catalogo_local.snapshot_local(db)
    assert snap["productos"][0]["destacado_pos"] is True
