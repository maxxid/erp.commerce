"""Corrige el saldo de efectivo guardado en los cierres viejos de caja.

El cierre total guardaba en `saldo_efectivo` el efectivo **esperado** por el
sistema, no el que el operador contó en el cajón. Ese número es la referencia
con la que la apertura siguiente sugiere "Conté en el cajón", así que el error
se arrastraba día a día: el cajón tenía $54.500, el sistema esperaba $50.000, y
la jornada siguiente arrancaba creyendo que había $50.000.

El monto contado sí quedó guardado, en el `cierre_parcial` de efectivo de cada
sesión. Este script lo lee y lo escribe en el cierre:

- Cierres con arqueo de efectivo  → `saldo_efectivo` = lo contado.
- Cierres sin arqueo de efectivo  → no se tocan (no hay número real; el
  esperado del sistema es la única referencia disponible).
- Cierres ya correctos            → no se tocan (el script es idempotente).

Dry-run por defecto. Con `--aplicar` escribe.

Uso en el server:

    cd /opt/erp-comercio && sudo -u erp bash -c 'source venv/bin/activate && \
        DATABASE_URL=sqlite:////data/erp/erp_comercio.db \
        python scripts/reparar_saldo_efectivo_cierres.py'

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
from app.models.movimiento_caja import MovimientoCaja  # noqa: E402
from app.services import caja_service  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("reparar_saldo_efectivo")

DEFAULT_URL = "sqlite:///erp_comercio.db"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=None, help="DATABASE_URL (default: env DATABASE_URL)")
    parser.add_argument("--aplicar", action="store_true",
                        help="Escribe el efectivo contado en los cierres")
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
        cierres = (
            db.query(MovimientoCaja)
            .filter(
                MovimientoCaja.tipo == "cierre",
                MovimientoCaja.medio_pago.is_(None),
            )
            .order_by(MovimientoCaja.id.asc())
            .all()
        )

        corregir = []
        sin_arqueo = 0
        ya_ok = 0

        for cierre in cierres:
            try:
                _, apertura = caja_service.obtener_sesion_por_cierre(db, cierre.id)
            except ValueError:
                sin_arqueo += 1
                continue
            contado = caja_service.efectivo_contado_desde_apertura(db, apertura)
            if contado is None:
                sin_arqueo += 1
                continue
            actual = cierre.saldo_efectivo
            if actual is not None and abs(actual - contado) <= 0.01:
                ya_ok += 1
                continue
            corregir.append((cierre, actual, contado))

        log.info("Cierres totales: %s", len(cierres))
        log.info("Sin arqueo de efectivo (no se tocan): %s", sin_arqueo)
        log.info("Ya con el saldo correcto: %s", ya_ok)
        log.info("A corregir: %s", len(corregir))
        log.info("")
        for cierre, actual, contado in corregir:
            fecha = cierre.created_at.strftime("%Y-%m-%d %H:%M") if cierre.created_at else "?"
            log.info(
                "   cierre #%-5s %s  actual=%12.2f  contado=%12.2f",
                cierre.id, fecha, actual if actual is not None else 0.0, contado,
            )

        if not corregir:
            log.info("Nada que corregir.")
            return 0

        if not args.aplicar:
            log.info("")
            log.info("DRY-RUN (nada escrito). Pasá --aplicar para escribir el saldo real.")
            return 0

        for cierre, _, contado in corregir:
            cierre.saldo_efectivo = contado
        db.commit()
        log.info("")
        log.info("APLICADO OK — %s cierre(s) corregido(s).", len(corregir))
        return 0
    except Exception as err:  # noqa: BLE001
        db.rollback()
        log.error("FALLÓ: %s", err)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
