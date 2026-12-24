"""Endurecimiento de autenticación.

Cubre los cuatro huecos que quedaban en `/api/auth/login`:
  - no había freno: se podían tirar contraseñas infinitas,
  - el admin arrancaba con `admin`/`admin`,
  - las claves se guardaban con sha256_crypt (más rápido de atacar),
  - el token vive en localStorage y no había CSP.

Acá se prueba el hash bcrypt (con migración de los viejos), el limitador por
usuario e IP, y que el index se sirva con un nonce en la CSP.
"""

import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

import app.models as _m  # noqa: F401  registra todos los modelos en Base.metadata
from app.auth import rate_limit
from app.auth.rate_limit import LimitadorIntentos
from app.auth.security import hash_password, necesita_rehash, verificar_password
from app.database import Base as _Base
from app.models import Usuario
from app.routers import auth as router_auth


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    _Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def ajustes_rapidos(monkeypatch):
    """bcrypt costo 4 para que la suite no tarde, y limitador limpio por test."""
    monkeypatch.setattr(router_auth.settings, "BCRYPT_ROUNDS", 4)
    monkeypatch.setattr(router_auth, "limitador_login", LimitadorIntentos())


@pytest.fixture
def licencia_ok(monkeypatch):
    monkeypatch.setattr(router_auth.licencia_service, "licencia_valida", lambda db: True)


def _request(ip="203.0.113.5"):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/auth/login",
            "headers": [],
            "client": (ip, 12345),
        }
    )


def _usuario(db, username=None, password="clave-buena", rol="admin", activo=True):
    user = Usuario(
        username=username or f"u{uuid.uuid4().hex[:8]}",
        password_hash=hash_password(password),
        nombre="Persona",
        rol=rol,
        activo=activo,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


class TestHashing:
    def test_las_claves_nuevas_son_bcrypt(self):
        hashed = hash_password("secreta1")

        assert hashed.startswith("$2b$")
        assert verificar_password("secreta1", hashed)
        assert not verificar_password("otra", hashed)

    def test_un_hash_sha256_viejo_sigue_sirviendo(self):
        from passlib.context import CryptContext

        viejo = CryptContext(schemes=["sha256_crypt"]).hash("clave-vieja")

        assert verificar_password("clave-vieja", viejo)
        assert necesita_rehash(viejo), "un hash sha256 debe migrarse en el próximo login"

    def test_un_bcrypt_al_dia_no_necesita_rehash(self):
        assert not necesita_rehash(hash_password("secreta1"))

    def test_un_hash_corrupto_no_rompe_la_verificacion(self):
        assert not verificar_password("lo que sea", "basura-no-es-un-hash")
        assert necesita_rehash("basura-no-es-un-hash")


class TestLimitador:
    def test_bloquea_al_llegar_al_maximo(self):
        lim = LimitadorIntentos()
        for _ in range(3):
            lim.registrar("k", maximo=3, ventana=60)

        assert lim.segundos_bloqueado("k", maximo=3, ventana=60) > 0

    def test_libera_al_pasar_la_ventana(self, monkeypatch):
        ahora = [1000.0]
        monkeypatch.setattr(rate_limit.time, "monotonic", lambda: ahora[0])
        lim = LimitadorIntentos()
        lim.registrar("k", maximo=2, ventana=60)
        lim.registrar("k", maximo=2, ventana=60)
        assert lim.segundos_bloqueado("k", maximo=2, ventana=60) > 0

        ahora[0] = 1061.0
        assert lim.segundos_bloqueado("k", maximo=2, ventana=60) == 0

    def test_limpiar_deja_pasar_de_nuevo(self):
        lim = LimitadorIntentos()
        for _ in range(2):
            lim.registrar("k", maximo=2, ventana=60)
        lim.limpiar("k")

        assert lim.segundos_bloqueado("k", maximo=2, ventana=60) == 0


class TestLoginConFreno:
    def test_bloquea_al_usuario_tras_los_fallos(self, db, licencia_ok, monkeypatch):
        monkeypatch.setattr(router_auth.settings, "LOGIN_MAX_INTENTOS", 3)
        monkeypatch.setattr(router_auth.settings, "LOGIN_MAX_INTENTOS_IP", 100)
        _usuario(db, username="admin_freno")
        req = _request()

        for _ in range(3):
            with pytest.raises(HTTPException) as exc:
                router_auth.login(
                    router_auth.LoginRequest(username="admin_freno", password="mala"),
                    req, db,
                )
            assert exc.value.status_code == 401

        with pytest.raises(HTTPException) as exc:
            router_auth.login(
                router_auth.LoginRequest(username="admin_freno", password="mala"),
                req, db,
            )
        assert exc.value.status_code == 429
        assert exc.value.headers["Retry-After"].isdigit()

    def test_bloquea_por_ip_aunque_roten_el_usuario(self, db, licencia_ok, monkeypatch):
        monkeypatch.setattr(router_auth.settings, "LOGIN_MAX_INTENTOS", 100)
        monkeypatch.setattr(router_auth.settings, "LOGIN_MAX_INTENTOS_IP", 2)
        req = _request()

        for nombre in ("u1", "u2"):
            with pytest.raises(HTTPException) as exc:
                router_auth.login(
                    router_auth.LoginRequest(username=nombre, password="mala"), req, db,
                )
            assert exc.value.status_code == 401

        with pytest.raises(HTTPException) as exc:
            router_auth.login(
                router_auth.LoginRequest(username="u3", password="mala"), req, db,
            )
        assert exc.value.status_code == 429

    def test_el_login_exitoso_limpia_los_fallos(self, db, licencia_ok, monkeypatch):
        monkeypatch.setattr(router_auth.settings, "LOGIN_MAX_INTENTOS", 2)
        monkeypatch.setattr(router_auth.settings, "LOGIN_MAX_INTENTOS_IP", 100)
        _usuario(db, username="bueno", password="clave-buena")
        req = _request()

        with pytest.raises(HTTPException):
            router_auth.login(
                router_auth.LoginRequest(username="bueno", password="mala"), req, db,
            )

        # Con una sola falla y la clave correcta entra, y el contador vuelve a 0.
        resp = router_auth.login(
            router_auth.LoginRequest(username="bueno", password="clave-buena"), req, db,
        )
        assert resp.data.access_token

        with pytest.raises(HTTPException) as exc:
            router_auth.login(
                router_auth.LoginRequest(username="bueno", password="mala"), req, db,
            )
        assert exc.value.status_code == 401, "el contador debía estar limpio tras el login"

    def test_un_login_valido_migra_el_hash_viejo(self, db, licencia_ok):
        from passlib.context import CryptContext

        viejo = CryptContext(schemes=["sha256_crypt"]).hash("clave-vieja")
        user = _usuario(db, username="migrar")
        user.password_hash = viejo
        db.commit()

        router_auth.login(
            router_auth.LoginRequest(username="migrar", password="clave-vieja"),
            _request(), db,
        )

        db.refresh(user)
        assert user.password_hash.startswith("$2")
        assert verificar_password("clave-vieja", user.password_hash)


class TestCabecerasDeSeguridad:
    def test_la_csp_usa_nonce_y_no_unsafe_inline_para_scripts(self):
        from app.main import _csp

        csp = _csp("nonce-abc")

        assert "script-src 'self' 'nonce-nonce-abc'" in csp
        assert "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
        assert "frame-ancestors 'none'" in csp
        assert "object-src 'none'" in csp

    def test_el_index_marca_los_scripts_inline_con_el_nonce(self, tmp_path):
        from app.main import _pagina_html

        index = tmp_path / "index.html"
        index.write_text(
            '<html><head><script>tema()</script>'
            '<script type="module" src="/app/assets/app.js"></script></head></html>',
            encoding="utf-8",
        )
        request = Request({"type": "http", "method": "GET", "path": "/app", "headers": []})
        request.state.csp_nonce = "nonce-de-prueba"

        respuesta = _pagina_html(request, str(index))
        html = respuesta.body.decode("utf-8")

        assert '<script nonce="nonce-de-prueba">tema()</script>' in html
        assert '<script type="module" src="/app/assets/app.js"></script>' in html
        assert respuesta.headers["cache-control"] == "no-store"
