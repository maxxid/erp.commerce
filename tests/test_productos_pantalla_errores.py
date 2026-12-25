"""Errores de Productos y Recategorizar que la pantalla escondía (24/12/2026).

`api.get/post` ya devuelve el contenido de `data`: leer `resp.data` otra vez da
vacío sin avisar. Así la lista de borrados salía siempre vacía y Recategorizar
anunciaba 0 cambios.
"""
import pathlib
import re
from datetime import datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.database import Base
from app.models.usuario import Usuario
from app.routers import productos as router
from app.schemas.producto import ProductoCreate, ProductoUpdate
from app.services import producto_service

VISTAS = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "src" / "views"


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def _producto_con_vencimiento(db):
    admin = Usuario(username="a", password_hash="x", nombre="A", rol="admin")
    db.add(admin)
    db.commit()
    datos = ProductoCreate(codigo_barras="7790000000001", nombre="Yogur", precio_venta=100).model_dump()
    producto = producto_service.crear_producto(db, datos)
    router.actualizar(producto.id, ProductoUpdate(fecha_vencimiento=datetime(2027, 1, 10)), db=db, user=admin)
    assert producto.fecha_vencimiento == datetime(2027, 1, 10)
    return producto, admin


def test_se_puede_quitar_la_fecha_de_vencimiento(db):
    producto, admin = _producto_con_vencimiento(db)
    router.actualizar(producto.id, ProductoUpdate(fecha_vencimiento=None), db=db, user=admin)
    assert producto.fecha_vencimiento is None


def test_editar_otro_campo_no_toca_la_fecha(db):
    producto, admin = _producto_con_vencimiento(db)
    router.actualizar(producto.id, ProductoUpdate(nombre="Yogur bebible"), db=db, user=admin)
    assert producto.fecha_vencimiento == datetime(2027, 1, 10)


def _alta(db, nombre):
    datos = ProductoCreate(codigo_barras="7790000000001", nombre=nombre, precio_venta=100).model_dump()
    return producto_service.crear_producto(db, datos)


def test_recuperar_un_borrado_lo_devuelve_con_su_codigo(db):
    producto, admin = _producto_con_vencimiento(db)
    router.desactivar(producto.id, db=db, user=admin)
    router.recuperar(producto.id, db=db, user=admin)
    assert producto.activo is True
    assert producto.codigo_barras == "7790000000001"
    with pytest.raises(HTTPException) as exc:
        router.recuperar(producto.id, db=db, user=admin)
    assert exc.value.status_code == 409


def test_recuperar_no_le_saca_el_codigo_a_otro_producto(db):
    viejo, admin = _producto_con_vencimiento(db)
    router.desactivar(viejo.id, db=db, user=admin)
    nuevo = _alta(db, "Yogur nuevo")
    router.recuperar(viejo.id, db=db, user=admin)
    assert nuevo.codigo_barras == "7790000000001"
    assert viejo.activo is True
    assert viejo.codigo_barras.startswith("MAN-")


def test_recuperar_retoma_el_codigo_si_quedo_libre(db):
    viejo, admin = _producto_con_vencimiento(db)
    router.desactivar(viejo.id, db=db, user=admin)
    nuevo = _alta(db, "Yogur nuevo")
    router.desactivar(nuevo.id, db=db, user=admin)
    router.recuperar(viejo.id, db=db, user=admin)
    assert viejo.codigo_barras == "7790000000001"
    assert nuevo.codigo_barras == f"7790000000001-borrado-{nuevo.id}"


def test_recategorizar_lee_el_resultado_real():
    texto = (VISTAS / "RecategorizarView.vue").read_text(encoding="utf-8")
    assert "resp?.aplicados" in texto
    assert "resp?.data" not in texto


def test_productos_muestra_los_borrados_y_no_esconde_el_error_al_borrar():
    texto = (VISTAS / "ProductsView.vue").read_text(encoding="utf-8")
    assert "filter(p => !p.activo)" in texto
    cuerpo = re.search(r"async function executeDelete\(\) \{(.*?)\n\}", texto, re.S).group(1)
    assert "local fallback" not in cuerpo
    assert cuerpo.index("api.delete") < cuerpo.index("toast.success") < cuerpo.index("catch (e)")
