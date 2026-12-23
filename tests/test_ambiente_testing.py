"""Switch Producción / Testing del login: lo hecho en testing no toca la base real."""

import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import ambientes, database
from app.auth import dependencies
from app.auth.security import hash_password
from app.main import app
from app.models import Categoria, Configuracion, Producto, Usuario
from app.routers import auth
from app.services import afip_service


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """Reemplaza al de conftest: TestClient abre un socket local en Windows."""
    def bloqueado(*args, **kwargs):
        raise RuntimeError("Los tests no pueden hacer red.")

    monkeypatch.setattr("requests.sessions.Session.request", bloqueado)


@pytest.fixture
def real(tmp_path, monkeypatch):
    motor = database.crear_engine(f"sqlite:///{(tmp_path / 'erp.db').as_posix()}")
    database.Base.metadata.create_all(bind=motor)
    Sesion = sessionmaker(autocommit=False, autoflush=False, bind=motor)
    monkeypatch.setattr(ambientes.settings, "BCRYPT_ROUNDS", 4, raising=False)
    monkeypatch.setattr(auth.licencia_service, "licencia_valida", lambda db: True)
    monkeypatch.setattr(database, "SessionLocal", Sesion)
    monkeypatch.setattr(dependencies, "SessionLocal", Sesion)
    monkeypatch.setattr(ambientes, "engine", motor)
    monkeypatch.setattr(ambientes, "_fabrica", None)
    with Sesion() as db:
        db.add_all([
            Usuario(username="duenio", nombre="Dueño", rol="admin", password_hash=hash_password("clave1")),
            Categoria(id=1, nombre="Almacén"),
            Producto(id=1, codigo_barras="779", nombre="Fideos", categoria_id=1, precio_venta=10, precio_costo=5, stock_actual=3),
            Configuracion(clave="mercadopago_access_token", valor="SECRETO-MP"),
            Configuracion(clave="ia_api_key", valor="SECRETO-IA"),
            Configuracion(clave="empresa_nombre", valor="Kiosco"),
        ])
        db.commit()
    yield Sesion
    if ambientes._fabrica:
        ambientes._fabrica.kw["bind"].dispose()
    motor.dispose()


@pytest.fixture
def web(real):
    return TestClient(app)  # sin `with`: no corre el startup ni sus tareas


def entrar(web, ambiente=None, clave="clave1"):
    cuerpo = {"username": "duenio", "password": clave}
    if ambiente:
        cuerpo["ambiente"] = ambiente
    r = web.post("/api/auth/login", json=cuerpo)
    if r.status_code != 200:
        return r
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def nombres(Sesion):
    with Sesion() as db:
        return {c.nombre for c in db.query(Categoria).all()}


def test_lo_creado_en_testing_no_aparece_en_produccion(web, real):
    prueba, verdad = entrar(web, "testing"), entrar(web)

    assert web.post("/api/categorias", json={"nombre": "Prueba"}, headers=prueba).status_code < 300
    assert "Prueba" not in nombres(real)
    assert "Prueba" in nombres(ambientes._fabrica)

    assert web.post("/api/categorias", json={"nombre": "Real"}, headers=verdad).status_code < 300
    assert "Real" in nombres(real)
    assert "Real" not in nombres(ambientes._fabrica)


def test_la_copia_trae_los_datos_sin_credenciales(web, real):
    entrar(web, "testing")

    with ambientes._fabrica() as db:
        assert db.query(Producto).one().nombre == "Fideos"
        assert {c.clave for c in db.query(Configuracion).all()} == {"empresa_nombre"}
    # Tampoco quedan en páginas libres del archivo.
    with open(ambientes.ruta_testing(), "rb") as f:
        assert b"SECRETO" not in f.read()
    with real() as db:
        assert db.query(Configuracion).count() == 3


def test_la_clave_se_valida_contra_produccion(web, real):
    assert entrar(web, "testing", clave="otra").status_code == 401
    entrar(web, "testing")
    with real() as db:
        db.query(Usuario).one().password_hash = hash_password("nueva1")
        db.commit()
    assert entrar(web, "testing").status_code == 401
    assert "Authorization" in entrar(web, "testing", clave="nueva1")


def test_un_usuario_dado_de_baja_sale_tambien_de_testing(web, real):
    prueba = entrar(web, "testing")
    assert web.get("/api/auth/me", headers=prueba).status_code == 200
    with real() as db:
        db.query(Usuario).one().activo = False
        db.commit()
    assert web.get("/api/auth/me", headers=prueba).status_code == 401


def test_respaldos_catalogo_y_licencias_no_se_tocan_desde_testing(web):
    prueba = entrar(web, "testing")
    for metodo, ruta in [
        ("GET", "/api/backups/local"), ("POST", "/api/backups/crear"),
        ("POST", "/api/catalogo/exportar"), ("POST", "/api/licencia/generar"),
    ]:
        cuerpo = {"cliente": "x", "machine_id": "y"} if "licencia" in ruta else None
        assert web.request(metodo, ruta, headers=prueba, json=cuerpo).status_code == 409, ruta


def test_no_factura_en_testing(web):
    entrar(web, "testing")
    with ambientes._fabrica() as db, pytest.raises(ValueError, match="testing"):
        afip_service.emitir_factura(db, None)


def test_una_copia_vieja_recibe_las_columnas_nuevas(web):
    entrar(web, "testing")
    ambientes._fabrica.kw["bind"].dispose()
    con = sqlite3.connect(ambientes.ruta_testing())
    con.execute("ALTER TABLE productos DROP COLUMN observaciones")
    con.commit()
    con.close()
    ambientes._fabrica = None

    with ambientes.sesion_testing() as db:
        assert db.query(Producto).one().observaciones is None


def test_apagado_no_deja_entrar_ni_usar_tokens_viejos(web, monkeypatch):
    prueba = entrar(web, "testing")
    monkeypatch.setattr(ambientes.settings, "TESTING_HABILITADO", False)

    assert entrar(web, "testing").status_code == 400
    assert web.get("/api/auth/me", headers=prueba).status_code == 401
    assert "Authorization" in entrar(web)
