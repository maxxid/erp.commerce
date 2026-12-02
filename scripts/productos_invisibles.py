"""Reporta los productos que no aparecen en ninguna pantalla pero ocupan el código.

Un producto en esta situación es el que rompe el POS: escanearlo no lo encuentra,
el buscador tampoco, pero al darlo de alta el sistema responde "ya existe".

Hay dos estados que producen eso:

1. `activo IS NULL` — la fila nunca recibió estado. Todos los listados filtran
   `activo == True`, así que no se ve, pero el UNIQUE de `codigo_barras` la
   cuenta igual. Nace de un INSERT sin el campo (SQL crudo, un restore viejo) o
   de un PUT con `{"activo": null}`, porque el DDL de la columna es nullable y
   sin default.
2. `codigo_barras LIKE '%-borrado-%'` — un borrado real (soft delete) al que el
   alta le sacó el código para liberarlo. Es correcto que no aparezca; se
   informa aparte para no confundirlo con el caso 1.

Dry-run por defecto. Con `--aplicar` normaliza los del caso 1 a activos (los
devuelve al catálogo, sin perder historial) y no toca los borrados.

Uso en el server:

    cd /opt/erp-comercio && sudo -u erp bash -c 'source venv/bin/activate && \
        DATABASE_URL=sqlite:////data/erp/erp_comercio.db \
        python scripts/productos_invisibles.py'

  y después la misma línea con `--aplicar`.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# --db se resuelve ANTES de importar app.database, que arma el engine con
# settings.DATABASE_URL en el momento del import.
_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument("--db", default=None)
_pre_args, _ = _pre.parse_known_args()
if _pre_args.db:
    os.environ["DATABASE_URL"] = _pre_args.db

from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.producto import Producto  # noqa: E402
from app.services import producto_service  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("productos_invisibles")

DEFAULT_URL = "sqlite:///erp_comercio.db"


def _fila(p):
    return f"#{p.id:<5} {p.codigo_barras:<22} {(p.nombre or '')[:40]}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=None, help="DATABASE_URL (default: env DATABASE_URL)")
    parser.add_argument("--aplicar", action="store_true",
                        help="Normaliza a activos los que tienen 'activo' NULL")
    args = parser.parse_args()

    log.info("DB: %s", settings.DATABASE_URL)
    if args.aplicar and settings.DATABASE_URL == DEFAULT_URL:
        log.error(
            "DATABASE_URL es el default (%s), que no es la DB de producción. "
            "Pasá DATABASE_URL=sqlite:////data/erp/erp_comercio.db o --db.",
            DEFAULT_URL,
        )
        return 1

    db = SessionLocal()
    try:
        sin_estado = (
            db.query(Producto)
            .filter(Producto.activo.is_(None))
            .order_by(Producto.id)
            .all()
        )
        codigos_liberados = (
            db.query(Producto)
            .filter(Producto.codigo_barras.like("%-borrado-%"))
            .order_by(Producto.id)
            .all()
        )
        total = db.query(Producto).count()

        log.info("Productos totales: %s", total)
        log.info("")
        log.info("1) activo = NULL (invisibles, bloquean el alta): %s", len(sin_estado))
        for p in sin_estado:
            log.info("   %s", _fila(p))
        log.info("")
        log.info("2) Código liberado por un borrado (no es un bug): %s", len(codigos_liberados))
        for p in codigos_liberados:
            log.info("   %s", _fila(p))

        if not sin_estado:
            log.info("")
            log.info("Nada que normalizar: no hay productos sin estado.")
            return 0

        if not args.aplicar:
            log.info("")
            log.info("DRY-RUN (nada escrito). Pasá --aplicar para devolverlos al catálogo.")
            return 0

        afectadas = producto_service.normalizar_activo_nulo(db)
        db.commit()
        log.info("")
        log.info("Normalizados a activos: %s", afectadas)
        log.info("APLICADO OK")
        return 0
    except Exception as err:  # noqa: BLE001
        db.rollback()
        log.error("FALLÓ: %s", err)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
