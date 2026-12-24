"""Limitador de intentos de login (en memoria, por proceso).

El POS corre con una sola instancia de uvicorn (ver Dockerfile/Procfile), así
que un contador en memoria alcanza para frenar el rociado de contraseñas sin
sumar Redis ni una tabla. La ventana es deslizante y se mide con
`time.monotonic()`, que no salta si el reloj del sistema cambia.

Con el POS expuesto en internet, `/api/auth/login` es lo primero que se prueba:
sin esto se pueden tirar contraseñas infinitas, y el usuario `admin` (el de
siempre) es el primer candidato.
"""

import threading
import time
from collections import deque


class LimitadorIntentos:
    """Cuenta fallos por clave dentro de una ventana deslizante."""

    def __init__(self, max_claves: int = 10000):
        self._lock = threading.Lock()
        self._fallos: dict[str, deque] = {}
        # Tope de memoria: un atacante que rota nombres de usuario no puede
        # hacer crecer el diccionario sin límite.
        self._max_claves = max_claves

    def _podar(self, clave: str, ahora: float, ventana: float):
        """Descarta los fallos viejos. Devuelve la cola viva o None."""
        cola = self._fallos.get(clave)
        if cola is None:
            return None
        while cola and ahora - cola[0] >= ventana:
            cola.popleft()
        if not cola:
            self._fallos.pop(clave, None)
            return None
        return cola

    def segundos_bloqueado(self, clave: str, maximo: int, ventana: float) -> int:
        """Segundos que faltan para salir del bloqueo, o 0 si puede intentar."""
        if maximo <= 0 or ventana <= 0:
            return 0
        ahora = time.monotonic()
        with self._lock:
            cola = self._podar(clave, ahora, ventana)
            if cola is None or len(cola) < maximo:
                return 0
            return max(1, int(ventana - (ahora - cola[0])) + 1)

    def registrar(self, clave: str, maximo: int, ventana: float) -> None:
        """Anota un fallo más para esa clave."""
        if maximo <= 0 or ventana <= 0:
            return
        ahora = time.monotonic()
        with self._lock:
            cola = self._podar(clave, ahora, ventana)
            if cola is None:
                if len(self._fallos) >= self._max_claves:
                    self._limpiar_vencidas(ahora, ventana)
                cola = deque()
                self._fallos[clave] = cola
            cola.append(ahora)
            # Guardar más que el máximo no aporta: el bloqueo ya está activo.
            while len(cola) > maximo:
                cola.popleft()

    def limpiar(self, clave: str) -> None:
        """Borra los fallos de una clave (login exitoso)."""
        with self._lock:
            self._fallos.pop(clave, None)

    def _limpiar_vencidas(self, ahora: float, ventana: float) -> None:
        for clave in list(self._fallos.keys()):
            self._podar(clave, ahora, ventana)
        if len(self._fallos) >= self._max_claves:
            self._fallos.clear()

    def reset(self) -> None:
        """Vacía el limitador (tests)."""
        with self._lock:
            self._fallos.clear()


limitador_login = LimitadorIntentos()


def ip_cliente(request) -> str:
    """IP real del cliente.

    Detrás de nginx (ver deploy/clientes/nginx.template.conf) el socket es
    127.0.0.1; sin esto todos los clientes compartirían un único contador. Los
    headers de proxy se confían sólo porque el servicio se publica a través de
    nginx; si se expone uvicorn directo, un atacante podría falsear la IP, pero
    el límite por usuario sigue aplicando.
    """
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()
    reenviada = request.headers.get("x-forwarded-for")
    if reenviada:
        return reenviada.split(",")[0].strip()
    cliente = getattr(request, "client", None)
    return cliente.host if cliente else "desconocido"
