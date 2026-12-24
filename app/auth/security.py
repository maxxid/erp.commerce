"""
Seguridad: hashing de contraseñas (bcrypt) y creación/verificación de JWT.
"""

import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.config import settings

# Las claves nuevas se guardan con bcrypt (sal + factor de trabajo). passlib
# queda sólo para verificar los `sha256_crypt` viejos: al primer login exitoso
# el hash se migra a bcrypt (ver `necesita_rehash`).
_legacy_context = CryptContext(schemes=["sha256_crypt"], deprecated="auto")

# bcrypt ignora todo lo que pase de 72 bytes. Se trunca explícitamente acá para
# que hashear y verificar usen exactamente los mismos bytes.
_BCRYPT_MAX_BYTES = 72


def _como_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def verificar_password(plain: str, hashed: str) -> bool:
    """Compara una contraseña en texto plano con su hash (bcrypt o viejo)."""
    if not hashed:
        return False
    if hashed.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(_como_bytes(plain), hashed.encode("ascii"))
        except (ValueError, TypeError, UnicodeEncodeError):
            return False
    try:
        return _legacy_context.verify(plain, hashed)
    except Exception:
        # Un hash corrupto en la base no debe tumbar el login: se trata como
        # credencial inválida.
        return False


def hash_password(password: str) -> str:
    """Genera el hash bcrypt (con sal) de una contraseña."""
    return bcrypt.hashpw(
        _como_bytes(password), bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)
    ).decode("ascii")


def necesita_rehash(hashed: str) -> bool:
    """True si el hash es de un esquema viejo o de menor costo que el actual.

    Se usa después de un login válido para subir las claves viejas a bcrypt sin
    pedirle a nadie que cambie la contraseña.
    """
    if not hashed or not hashed.startswith(("$2a$", "$2b$", "$2y$")):
        return True
    try:
        costo = int(hashed.split("$")[2])
    except (IndexError, ValueError):
        return True
    return costo < settings.BCRYPT_ROUNDS


def crear_token(data: dict, expires_minutes: Optional[int] = None) -> str:
    """Crea un token JWT con los datos proporcionados.

    Args:
        data: Diccionario con los claims (ej: {"sub": username, "rol": "admin"}).
        expires_minutes: Duración del token en minutos. Usa settings por defecto.

    Returns:
        Token JWT codificado.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decodificar_token(token: str) -> Optional[dict]:
    """Decodifica y valida un token JWT.

    Returns:
        Diccionario con los claims si el token es válido, None si no.
    """
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except JWTError:
        return None
