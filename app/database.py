"""
Motor de base de datos SQLAlchemy.

Proporciona:
- engine: conexión a la BD
- SessionLocal: fábrica de sesiones por request
- Base: clase base declarativa para modelos
- get_db: dependency de FastAPI para obtener sesión (producción o testing)
- get_db_produccion: igual, pero siempre contra la base real
"""

import logging
from fastapi import HTTPException, Request
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

logger = logging.getLogger(__name__)


def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    # Habilitar FK en SQLite (por defecto desactivadas)
    cursor.execute("PRAGMA foreign_keys=ON")
    # WAL: lo necesita Litestream para replicar la base en vivo (Fase G,
    # ver FASE_G_CONTINUIDAD.md) y además deja a los lectores sin esperar
    # al que escribe, que en un mostrador con varias cajas es lo que importa.
    # Es persistente: queda grabado en la base, la línea sólo asegura que
    # una base nueva también arranque así.
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.fetchone()
    cursor.close()


def crear_engine(url: str):
    es_sqlite = "sqlite" in url
    motor = create_engine(
        url,
        connect_args={"check_same_thread": False} if es_sqlite else {},
        echo=False,
    )
    if es_sqlite:
        event.listen(motor, "connect", _set_sqlite_pragma)
    return motor


engine = crear_engine(settings.DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def verificar_db():
    """Verifica que la DB sea la correcta (tablas esenciales existem)."""
    if "sqlite" not in settings.DATABASE_URL:
        return
    with engine.connect() as conn:
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()
        tablas = {r[0] for r in result}
        tablas_esenciales = {"usuarios", "productos", "ventas", "auditoria"}
        faltantes = tablas_esenciales - tablas
        if faltantes:
            logger.warning(
                f"DB puede no ser la correcta. Tablas faltantes: {faltantes}. "
                f"Tablas encontradas: {tablas}. DATABASE_URL: {settings.DATABASE_URL}"
            )
        else:
            logger.info(f"DB verificada OK. Tablas: {sorted(tablas)}")


verificar_db()


def get_db_produccion():
    """Sesión contra la base real, sin importar el ambiente del token."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db(request: Request):
    """Dependency de FastAPI: sesión de BD del ambiente en el que se inició sesión."""
    from app import ambientes
    from app.auth.security import decodificar_token

    esquema, _, token = request.headers.get("authorization", "").partition(" ")
    claims = decodificar_token(token.strip()) if esquema.lower() == "bearer" else None
    if claims and claims.get("amb") == ambientes.TESTING:
        if not ambientes.testing_disponible():
            raise HTTPException(status_code=401, detail="El ambiente de testing no está habilitado")
        db = ambientes.sesion_testing()
    else:
        db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
