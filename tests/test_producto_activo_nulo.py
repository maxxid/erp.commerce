"""Un producto con `activo` NULL no puede quedar invisible ocupando el código.

**El síntoma que reportó el dueño** con el `7794110097205`:

- el POS de ventas no lo encuentra al escanear
- en Productos no aparece en el buscador
- pero al darlo de alta responde "ya existe"

Es el mismo síntoma de la Fase H, con otra causa. El DDL real de `productos`
creó `activo` como `BOOLEAN` **nullable y sin default** (`create_all` de una
columna con `default=True` de Python no escribe DEFAULT), así que:

- una fila insertada sin el campo (SQL crudo, restore viejo) queda en `NULL`
- `PUT /api/productos/{id}` con `{"activo": null}` también la dejaba en `NULL`

Todos los listados filtran `activo == True`, así que esa fila no aparece en
ninguna pantalla, pero el UNIQUE de `codigo_barras` la sigue contando.

Acá se cubre que:
- el alta pase y devuelva el producto al catálogo, en vez de un 409 fantasma
- el producto normalizado aparezca en la lista y en el POS
- el lookup lo encuentre en la base local (y no salga a buscar afuera)
- un `{"activo": null}` no vuelva a dejar el producto invisible
- el barrido del arranque normalice las filas viejas y sea idempotente
- las filas realmente borradas sigan comportándose como antes
"""

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.database import Base as _Base
import app.models  # noqa: F401  registra todos los modelos en Base
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.routers import productos as productos_router
from app.schemas.producto import ProductoCreate, ProductoLookupRequest, ProductoUpdate
from app.services import producto_service

CODIGO = "7794110097205"


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _foreign_keys_on(conn, _recurso):
        conn.execute("PRAGMA foreign_keys=ON")

    _Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def admin(db):
    user = Usuario(username="dueño", password_hash="x", nombre="Dueño", rol="admin")
    db.add(user)
    db.commit()
    return user


def _fila_sin_estado(db, codigo=CODIGO, nombre="Producto que quedó sin estado"):
    """Inserta por SQL crudo, como quedó la fila en producción: activo en NULL."""
    db.execute(
        text(
            "INSERT INTO productos (codigo_barras, nombre, tipo_venta, precio_venta, activo) "
            "VALUES (:codigo, :nombre, 'unidad', 100, NULL)"
        ),
        {"codigo": codigo, "nombre": nombre},
    )
    db.commit()
    return db.query(Producto).filter(Producto.codigo_barras == codigo).one()


def _crear(db, codigo=CODIGO, nombre="Producto real", precio=2500):
    data = ProductoCreate(codigo_barras=codigo, nombre=nombre, precio_venta=precio).model_dump()
    return producto_service.crear_producto(db, data)


def test_el_sintoma_original_fila_invisible_que_bloquea_el_alta(db):
    """Sin el fix: no está en la lista, el lookup no la ve y el alta da 409."""
    _fila_sin_estado(db)

    assert producto_service.obtener_por_barcode(db, CODIGO) is None, "No la ve el lookup"
    assert producto_service.listar_productos(db)[1] == 0, "No está en el listado"

    with pytest.raises(Exception) as exc:
        _crear(db)
    assert "UNIQUE" in str(getattr(exc.value, "orig", exc.value)), "Choca contra el UNIQUE"


def test_el_alta_normaliza_la_fila_y_devuelve_el_producto_al_catalogo(db, admin):
    fila = _fila_sin_estado(db)

    with pytest.raises(HTTPException) as exc:
        productos_router.crear(
            ProductoCreate(codigo_barras=CODIGO, nombre="Otro nombre", precio_venta=100),
            db=db, user=admin,
        )

    assert exc.value.status_code == 400
    assert "Producto que quedó sin estado" in exc.value.detail, (
        "El mensaje tiene que decir cuál es el producto que retiene el código"
    )

    # El request termina en error: FastAPI cierra la sesión y descarta lo que no
    # se commiteó. Si la normalización no se persistió, el producto sigue
    # invisible y el mensaje se repite en cada intento, para siempre.
    db.rollback()

    db.refresh(fila)
    assert fila.activo is True, "La fila vuelve al catálogo en vez de quedar invisible"
    assert fila.codigo_barras == CODIGO, "Conserva su código: no se duplica el producto"

    productos, total = producto_service.listar_productos(db)
    assert total == 1 and productos[0].id == fila.id, "Ahora se ve en Productos y en el POS"


def test_el_lookup_la_encuentra_en_la_base_local(db, admin, monkeypatch):
    fila = _fila_sin_estado(db)

    # Si el lookup sale a buscar afuera es porque no la vio en local.
    monkeypatch.setattr(
        productos_router.lk, "lookup_producto",
        lambda code, fuente=None: pytest.fail("No tiene que ir a fuentes externas"),
    )

    resp = productos_router.lookup(ProductoLookupRequest(barcode=CODIGO), db=db, user=admin)

    assert resp.message == "Encontrado en base local"
    assert resp.data.id == fila.id


def test_un_put_con_activo_null_no_vuelve_a_dejar_el_producto_invisible(db):
    producto = _crear(db)
    data = ProductoUpdate(activo=None).model_dump(exclude_unset=True)

    producto_service.actualizar_producto(db, producto, data)

    db.refresh(producto)
    assert producto.activo is True, "El None se ignora: el producto sigue visible"
    assert producto_service.listar_productos(db)[1] == 1


def test_el_barrido_del_arranque_normaliza_y_es_idempotente(db):
    fila = _fila_sin_estado(db)

    assert producto_service.normalizar_activo_nulo(db) == 1
    db.commit()
    db.refresh(fila)
    assert fila.activo is True

    assert producto_service.normalizar_activo_nulo(db) == 0, "La segunda vuelta no toca nada"


def test_el_lookup_guardado_normaliza_la_fila(db):
    fila = _fila_sin_estado(db)

    producto = producto_service.guardar_desde_lookup(db, {
        "codigo_barras": CODIGO, "nombre": "Nombre de la fuente", "fuente": "carrefour",
    })

    assert producto.id == fila.id, "Reusa la fila existente en vez de duplicarla"
    db.refresh(fila)
    assert fila.activo is True
    assert fila.nombre == "Nombre de la Fuente", "Se actualiza con los datos de la fuente"


def test_los_borrados_reales_siguen_igual(db):
    """El fix no puede romper la Fase H: un borrado de verdad libera el código."""
    viejo = _crear(db, nombre="Coca Cola 2.25L")
    producto_service.actualizar_producto(db, viejo, {"activo": False})

    nuevo = _crear(db, nombre="Coca Cola 2.25L real")

    assert nuevo.id != viejo.id
    assert nuevo.codigo_barras == CODIGO
    db.refresh(viejo)
    assert viejo.activo is False
    assert viejo.codigo_barras == f"{CODIGO}-borrado-{viejo.id}"
