"""Ambientes Producción / Testing dentro de la misma instalación.

Testing es una copia de la base real en un archivo aparte, sin las credenciales
de servicios externos: ahí no se puede cobrar, facturar ni avisar de verdad. A
qué base va cada request lo decide el claim `amb` del token (ver `get_db`), así
que una sesión de testing nunca escribe en producción. Lo que no tiene token
(webhook de MercadoPago, tareas programadas) es siempre producción.
"""

import os
import sqlite3
import threading
from contextlib import closing

from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, crear_engine, engine

PRODUCCION = "produccion"
TESTING = "testing"

_CONFIG_EXTERNA = (
    "mercadopago_%", "afip_%", "telegram_%", "s360_%", "r2_%", "qr_interop_%",
    "facturacion_provider", "%token%", "%secret%", "%api_key%", "%password%",
)

_lock = threading.Lock()
_fabrica = None


def _ruta_produccion() -> str:
    ruta = engine.url.database if engine.url.get_backend_name() == "sqlite" else None
    return "" if not ruta or ruta == ":memory:" else ruta


def ruta_testing() -> str:
    base, extension = os.path.splitext(_ruta_produccion())
    return f"{base}_testing{extension or '.db'}"


def testing_disponible() -> bool:
    return settings.TESTING_HABILITADO and bool(_ruta_produccion())


def _copiar_produccion(destino: str) -> None:
    # Se arma en un archivo temporal: una copia cortada a la mitad, o con las
    # credenciales todavía adentro, no puede quedar como base de testing.
    temporal = f"{destino}.tmp"
    if os.path.exists(temporal):
        os.remove(temporal)
    with closing(sqlite3.connect(_ruta_produccion())) as origen, closing(sqlite3.connect(temporal)) as copia:
        origen.backup(copia)
        copia.execute("PRAGMA journal_mode=DELETE")
        condicion = " OR ".join(["clave LIKE ?"] * len(_CONFIG_EXTERNA))
        copia.execute(f"DELETE FROM configuraciones WHERE {condicion}", _CONFIG_EXTERNA)
        copia.commit()
        copia.execute("VACUUM")
    os.replace(temporal, destino)


def sesion_testing() -> Session:
    """Sesión contra la base de testing. La crea la primera vez que se usa."""
    global _fabrica
    if _fabrica is None:
        with _lock:
            if _fabrica is None:
                from app.main import _migrate_new_columns

                ruta = ruta_testing()
                if not os.path.exists(ruta):
                    _copiar_produccion(ruta)
                motor = crear_engine(f"sqlite:///{ruta}")
                # Una copia de una versión anterior necesita las columnas nuevas.
                Base.metadata.create_all(bind=motor)
                _migrate_new_columns(motor)
                _fabrica = sessionmaker(autocommit=False, autoflush=False, bind=motor)
    return _fabrica()


def es_testing(db: Session) -> bool:
    return _fabrica is not None and db.get_bind() is _fabrica.kw["bind"]


def sincronizar_acceso(db_produccion: Session, usuario) -> None:
    """Lleva a testing el usuario que entra y la licencia vigente."""
    from app.models.licencia import Licencia
    from app.models.usuario import Usuario

    db = sesion_testing()
    try:
        copia = db.query(Usuario).filter(Usuario.username == usuario.username).first()
        if copia is None:
            copia = Usuario(username=usuario.username)
            db.add(copia)
        for campo in ("password_hash", "nombre", "rol", "permisos", "activo"):
            setattr(copia, campo, getattr(usuario, campo))

        db.query(Licencia).delete()
        columnas = [c.name for c in Licencia.__table__.columns]
        for lic in db_produccion.query(Licencia).all():
            db.add(Licencia(**{c: getattr(lic, c) for c in columnas}))
        db.commit()
    finally:
        db.close()
