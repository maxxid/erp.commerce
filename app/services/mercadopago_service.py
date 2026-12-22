"""Servicio de MercadoPago para cobros con QR y terminal Point.

1. crear_orden_qr() / crear_orden_pos() crean la orden y la guardan en
   `ordenes_mercadopago`.
2. El webhook o la pantalla disparan sincronizar_orden(), que consulta a MP y
   confirma la venta sólo si MP dice que está pagada.
3. cancelar_orden() la anula en MP para que nadie pague un cobro descartado.
"""

import logging
import re
import threading
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional
from sqlalchemy.orm import Session
from app.models.orden_mp import OrdenMercadoPago
from app.services import config_service

logger = logging.getLogger(__name__)

_candado_registro = threading.Lock()
_cuentas: dict = {}


class ErrorMercadoPago(ValueError):
    """MP rechazó el pedido (status) o no respondió (status None)."""

    def __init__(self, mensaje: str, status: int | None = None):
        super().__init__(mensaje)
        self.status = status


def get_mercadopago_config(db: Session) -> dict:
    return {
        "enabled": config_service.get_config(db, "mercadopago_enabled") == "true",
        "access_token": config_service.get_config(db, "mercadopago_access_token") or "",
        "store_id": config_service.get_config(db, "mercadopago_store_id") or "",
        "external_store_id": config_service.get_config(db, "mercadopago_external_store_id") or "",
        "pos_id_qr": config_service.get_config(db, "mercadopago_pos_id_qr") or "",
        "external_pos_id": config_service.get_config(db, "mercadopago_external_pos_id") or "",
        "pos_id_smart": config_service.get_config(db, "mercadopago_pos_id_smart") or "",
        "user_id": config_service.get_config(db, "mercadopago_user_id") or "",
        "mode": config_service.get_config(db, "mercadopago_mode") or "sandbox",
        "qr_fijo_modo": config_service.get_config(db, "mercadopago_qr_fijo_modo") or "dinamico",
        "webhook_secret": config_service.get_config(db, "mercadopago_webhook_secret") or "",
    }


def _get_api_base(mode: str) -> str:
    return "https://api.mercadopago.com"


def monto_mp(valor) -> str:
    """Monto como lo pide MP: string con exactamente dos decimales."""
    return str(Decimal(str(valor or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _credenciales(db: Session) -> dict:
    config = get_mercadopago_config(db)
    if not config["enabled"]:
        raise ValueError("MercadoPago no está habilitado")
    if not config["access_token"]:
        raise ValueError("MercadoPago access token no configurado")
    return config


def _pedir(config: dict, metodo: str, ruta: str, cuerpo: dict | None = None, params: dict | None = None) -> dict:
    """Llama a la API de MP. Lanza ErrorMercadoPago con el motivo que informa MP."""
    import requests

    headers = {
        "Authorization": f"Bearer {config['access_token']}",
        "Content-Type": "application/json",
    }
    if metodo == "POST":
        headers["X-Idempotency-Key"] = str(uuid.uuid4())
    try:
        resp = requests.request(
            metodo, f"{_get_api_base(config['mode'])}{ruta}",
            headers=headers, json=cuerpo, params=params, timeout=15,
        )
    except requests.RequestException as e:
        logger.error(f"Error de conexión a MercadoPago: {e}")
        raise ErrorMercadoPago("No se pudo conectar con MercadoPago")

    if resp.status_code not in (200, 201):
        logger.error(f"MP API error: {metodo} {ruta} {resp.status_code} - {resp.text}")
        raise ErrorMercadoPago(f"MercadoPago respondió {resp.status_code}: {_motivo(resp)}", resp.status_code)
    return resp.json()


def _motivo(resp) -> str:
    try:
        data = resp.json()
        errores = data.get("errors") or []
        if errores:
            partes = [errores[0].get("message") or errores[0].get("code") or ""]
            partes += [str(d) for d in (errores[0].get("details") or [])[:2]]
            return " ".join(x for x in partes if x)[:250]
        return str(data.get("message") or data)[:250]
    except (ValueError, AttributeError):
        return resp.text[:250]


def _crear_orden(db: Session, venta, medio_pago: str, descuento: float, armar) -> dict:
    config = _credenciales(db)
    descuento = float(descuento or 0)
    if descuento < 0 or descuento >= (venta.subtotal or 0):
        raise ValueError("El descuento tiene que ser menor al total de la venta")
    monto = monto_mp(venta.subtotal - descuento)

    # Un QR anterior de la misma venta no puede quedar pagable: se cobraría dos veces.
    for previa in _ordenes_abiertas(db, venta.id):
        if cancelar_orden(db, previa)["cobrada"]:
            raise ValueError("El cobro anterior de esta venta ya está pagado")

    referencia = f"venta_{venta.id}_{uuid.uuid4().hex[:8]}"
    cuerpo = {
        "description": f"Venta {venta.numero}"[:150],
        "external_reference": referencia,
        "expiration_time": "PT15M",
        "transactions": {"payments": [{"amount": monto}]},
        **armar(config, monto),
    }
    data = _pedir(config, "POST", "/v1/orders", cuerpo)
    if not data.get("id"):
        raise ErrorMercadoPago("MercadoPago no devolvió la orden de cobro")

    db.add(OrdenMercadoPago(
        order_id=data["id"], external_reference=referencia, venta_id=venta.id,
        medio_pago=medio_pago, monto=float(monto), descuento=descuento,
        estado=data.get("status") or "created", detalle=data.get("status_detail"),
    ))
    db.commit()
    logger.info(f"Orden MP {data['id']} creada para {venta.numero}: {medio_pago} ${monto}")
    return {
        "order_id": data["id"],
        "status": data.get("status"),
        "qr_data": (data.get("type_response") or {}).get("qr_data"),
        "monto": float(monto),
        "cuenta_prueba": es_cuenta_prueba(config),
    }


def crear_orden_qr(db: Session, venta, descuento: float = 0.0) -> dict:
    """Crea la orden QR. En modo híbrido la recibe también el QR fijo de la caja."""
    def armar(config, monto):
        if not config["external_pos_id"]:
            raise ValueError("No se encontró external_pos_id. Creá una caja primero en Ajustes.")
        modo = "hybrid" if config["qr_fijo_modo"] == "hibrido" else "dynamic"
        return {
            "type": "qr",
            "total_amount": monto,
            "config": {"qr": {"external_pos_id": config["external_pos_id"], "mode": modo}},
            "items": [{
                "title": f"Venta {venta.numero}",
                "unit_price": monto,
                "quantity": 1,
                "unit_measure": "unit",
            }],
        }
    return _crear_orden(db, venta, "mercadopago_qr", descuento, armar)


def crear_orden_pos(db: Session, venta, descuento: float = 0.0) -> dict:
    """Envía el cobro a la terminal Point; el cliente elige el medio en el dispositivo."""
    def armar(config, monto):
        terminal = config["pos_id_smart"].strip()
        if "__" not in terminal:
            raise ValueError(
                "Falta el ID de la terminal Point en Ajustes. Tiene el formato MODELO__SERIE, "
                "por ejemplo NEWLAND_N950__N950NCB801293324"
            )
        return {"type": "point", "config": {"point": {"terminal_id": terminal}}}
    return _crear_orden(db, venta, "mercadopago_pos", descuento, armar)


def _ordenes_abiertas(db: Session, venta_id: int) -> list:
    return (
        db.query(OrdenMercadoPago)
        .filter(OrdenMercadoPago.venta_id == venta_id, OrdenMercadoPago.estado == "created")
        .all()
    )


def obtener_estado_orden(db: Session, order_id: str) -> dict:
    """Consulta la orden en MP."""
    return _pedir(_credenciales(db), "GET", f"/v1/orders/{order_id}")


def sincronizar_orden(db: Session, orden: OrdenMercadoPago) -> dict:
    """Pregunta a MP cómo está la orden y, si está pagada, registra la venta.

    Es el único camino que confirma una venta por MP: ni el webhook ni la
    pantalla deciden, sólo avisan que hay que consultar.
    """
    if orden.registro is None:
        data = obtener_estado_orden(db, orden.order_id)
        _guardar_estado(db, orden, data)
        if orden.estado == "processed":
            _registrar_cobro(db, orden, data)
    return resumen_orden(db, orden)


def _guardar_estado(db: Session, orden: OrdenMercadoPago, data: dict) -> None:
    pagos = (data.get("transactions") or {}).get("payments") or [{}]
    orden.estado = data.get("status") or orden.estado
    orden.detalle = (pagos[0].get("status_detail") or data.get("status_detail") or "")[:60] or None
    db.commit()


def _registrar_cobro(db: Session, orden: OrdenMercadoPago, data: dict) -> None:
    from app.models.venta import Venta
    from app.services import auditoria_service, venta_service

    # El webhook y la pantalla pueden llegar juntos: sin el candado la venta se
    # confirmaría dos veces (stock y caja duplicados).
    with _candado_registro:
        db.expire_all()
        if orden.registro is not None:
            return
        venta = db.query(Venta).filter(Venta.id == orden.venta_id).first()

        coincide = (
            data.get("external_reference") == orden.external_reference
            and monto_mp(data.get("total_amount") or orden.monto) == monto_mp(orden.monto)
            and venta is not None
            and monto_mp(venta.subtotal - orden.descuento) == monto_mp(orden.monto)
        )
        if not coincide or venta.estado != "pendiente":
            orden.registro = "conflicto"
            db.commit()
            logger.error(f"Pago MP {orden.order_id} acreditado pero la venta {orden.venta_id} no está para cobrar")
            if venta is not None:
                auditoria_service.registrar(
                    db, venta.usuario_id, "mp_pago_en_conflicto", venta.id, venta.numero,
                    {"order_id": orden.order_id, "monto": orden.monto, "estado_venta": venta.estado},
                )
            return

        try:
            venta_service.confirmar_venta(db, venta, medio_pago=orden.medio_pago, descuento=orden.descuento)
        except ValueError:
            # Rechazo previo a tocar nada (ej: caja cerrada): se puede reintentar.
            db.rollback()
            raise
        except Exception:
            # confirmar_venta guarda por etapas: reintentar podría descontar stock dos veces.
            db.rollback()
            orden.registro = "fallo"
            db.commit()
            logger.exception(f"Pago MP {orden.order_id} acreditado pero falló el registro de la venta {orden.venta_id}")
            return
        orden.registro = "registrada"
        db.commit()
        logger.info(f"Venta {venta.numero} confirmada por pago MP {orden.order_id}")
        auditoria_service.registrar(
            db, venta.usuario_id, "venta_confirmada", venta.id, venta.numero,
            {"medio_pago": orden.medio_pago, "total": venta.total, "items": len(venta.items),
             "descuento": orden.descuento, "order_id": orden.order_id},
        )


def cancelar_orden(db: Session, orden: OrdenMercadoPago) -> dict:
    """Cancela la orden en MP. Si justo la pagaron, registra la venta."""
    try:
        data = _pedir(_credenciales(db), "POST", f"/v1/orders/{orden.order_id}/cancel")
        _guardar_estado(db, orden, data)
    except ErrorMercadoPago as e:
        if e.status is None:
            raise
        resumen = sincronizar_orden(db, orden)
        if orden.estado == "created":
            raise
        return resumen
    return resumen_orden(db, orden)


_MENSAJES_ESTADO = {
    "expired": "El cobro venció sin pagarse. Generá otro.",
    "canceled": "El cobro fue cancelado.",
    "refunded": "El pago fue devuelto al cliente.",
}


def resumen_orden(db: Session, orden: OrdenMercadoPago) -> dict:
    mensaje = _MENSAJES_ESTADO.get(orden.estado, "")
    if orden.detalle == "in_review":
        mensaje = "MercadoPago está revisando el pago."
    if orden.registro == "conflicto":
        mensaje = "MercadoPago acreditó este pago, pero la venta ya no estaba pendiente. Revisala en Ventas antes de cobrar de nuevo."
    elif orden.registro == "fallo":
        mensaje = "MercadoPago acreditó el pago, pero la venta no se pudo registrar completa. No cobres de nuevo y revisala en Ventas."
    return {
        "order_id": orden.order_id,
        "venta_id": orden.venta_id,
        "estado": orden.estado,
        "detalle": orden.detalle,
        "registrada": orden.registro == "registrada",
        "cobrada": orden.estado == "processed",
        "mensaje": mensaje,
    }


def ultima_orden(db: Session, venta_id: int) -> Optional[OrdenMercadoPago]:
    return (
        db.query(OrdenMercadoPago)
        .filter(OrdenMercadoPago.venta_id == venta_id)
        .order_by(OrdenMercadoPago.id.desc())
        .first()
    )


def _cuenta(config: dict) -> dict:
    token = config["access_token"]
    if token not in _cuentas:
        data = _pedir(config, "GET", "/users/me")
        nick = str(data.get("nickname") or "")
        _cuentas.clear()
        _cuentas[token] = {
            "user_id": str(data.get("id") or ""),
            "nickname": nick,
            "prueba": "test_user" in (data.get("tags") or [])
            or re.match(r"(TESTUSER|TEST|TETE)\d", nick.upper()) is not None
            or str(data.get("email") or "").endswith("@testuser.com"),
        }
    return _cuentas[token]


def es_cuenta_prueba(config: dict) -> bool:
    try:
        return _cuenta(config)["prueba"]
    except ErrorMercadoPago:
        return False


def diagnosticar(db: Session) -> dict:
    """Revisa la configuración contra MP y dice en criollo qué falta."""
    config = _credenciales(db)
    puntos = []

    def anotar(estado, titulo, detalle):
        puntos.append({"estado": estado, "titulo": titulo, "detalle": detalle})

    try:
        _cuentas.clear()
        cuenta = _cuenta(config)
    except ErrorMercadoPago as e:
        anotar("error", "Access Token", str(e))
        return {"puntos": puntos, "ordenes": []}

    if cuenta["prueba"]:
        anotar(
            "error", "Cuenta de PRUEBA",
            f"El Access Token es de {cuenta['nickname']}, un vendedor de prueba. El QR se lee y muestra el importe, "
            "pero una cuenta real no puede pagarlo. Para cobrar de verdad cargá el Access Token de producción de tu "
            "cuenta y volvé a crear la sucursal y la caja; para probar, pagá con el comprador de prueba.",
        )
    else:
        anotar("ok", "Cuenta real", f"{cuenta['nickname']}. Probá pagando desde otra cuenta: MercadoPago no permite pagarse a uno mismo.")

    if not config["external_pos_id"]:
        anotar("error", "Caja", "Falta crear la caja o cargar su External POS ID.")
    else:
        try:
            data = _pedir(config, "GET", "/v2/pos", params={"external_id": config["external_pos_id"]})
            cajas = [x for x in (data.get("data") or data.get("results") or []) if x.get("external_id") == config["external_pos_id"]]
            if not cajas:
                anotar("error", "Caja", f"La caja {config['external_pos_id']} no existe en esta cuenta. Creala de nuevo desde Ajustes.")
            elif cajas[0].get("status") == "inactive":
                anotar("error", "Caja", f"La caja {config['external_pos_id']} está inactiva en MercadoPago.")
            else:
                anotar("ok", "Caja", f"{config['external_pos_id']} existe en esta cuenta.")
        except ErrorMercadoPago as e:
            anotar("aviso", "Caja", f"No se pudo verificar. {e}")

    if config["qr_fijo_modo"] == "hibrido":
        anotar("ok", "QR fijo", "Recibe el importe de cada venta. Tiene que ser el QR de la caja configurada acá.")
    else:
        anotar("aviso", "QR fijo", "En modo Dinámico el QR impreso no recibe la venta y el cliente queda esperando. Para usarlo elegí Híbrido.")

    if config["webhook_secret"]:
        anotar("ok", "Webhook", "Con clave secreta.")
    else:
        anotar("aviso", "Webhook", "Sin clave secreta. Igual es seguro: cada pago se verifica con MercadoPago.")

    ordenes = db.query(OrdenMercadoPago).order_by(OrdenMercadoPago.id.desc()).limit(5).all()
    for orden in ordenes:
        if orden.estado == "created":
            try:
                sincronizar_orden(db, orden)
            except ValueError as e:
                logger.warning(f"Diagnóstico MP: orden {orden.order_id}: {e}")
    return {
        "puntos": puntos,
        "ordenes": [
            {**resumen_orden(db, o), "venta_numero": o.venta.numero, "monto": o.monto}
            for o in ordenes
        ],
    }


def validar_firma_webhook(
    x_signature: str | None,
    x_request_id: str | None,
    data_id: str | None,
    db: Session,
) -> bool:
    """Valida la firma de un webhook de MercadoPago usando HMAC-SHA256.

    Segun documentacion oficial de MP, el header X-Signature tiene el formato:
    ts=timestamp,v1=firma_hex

    El manifest se arma como:
    id:{data_id_lower};request-id:{x_request_id};ts:{timestamp};

    Args:
        x_signature: Header X-Signature de MercadoPago
        x_request_id: Header X-Request-Id de MercadoPago
        data_id: Query param data.id (el order_id)
        db: Sesion de DB para leer el secret

    Returns:
        True si la firma es valida o no hay secret configurado (se permite)
        False si la firma no coincide (posible intento de fraude)
    """
    import hashlib
    import hmac

    config = get_mercadopago_config(db)
    webhook_secret = config.get("webhook_secret", "")

    if not webhook_secret:
        logger.info("Webhook MP: no hay secret configurado, se omite validacion de firma")
        return True

    if not x_signature:
        logger.warning("Webhook MP: falta header X-Signature, se rechazara")
        return False

    ts = None
    hash_value = None
    for part in x_signature.split(","):
        if "=" not in part:
            continue
        key, _, value = part.partition("=")
        key = key.strip()
        value = value.strip()
        if key == "ts":
            ts = value
        if key == "v1":
            hash_value = value

    if not ts or not hash_value:
        logger.warning(f"Webhook MP: X-Signature sin ts o hash: {x_signature}")
        return False

    if not data_id:
        logger.warning("Webhook MP: falta data.id para validar firma")
        return False

    data_id_lower = data_id.lower()

    parts = []
    parts.append(f"id:{data_id_lower}")
    if x_request_id:
        parts.append(f"request-id:{x_request_id}")
    parts.append(f"ts:{ts}")
    manifest = ";".join(parts) + ";"

    computed = hmac.new(
        webhook_secret.encode("utf-8"),
        manifest.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed, hash_value):
        logger.warning("Webhook MP: firma invalida")
        return False

    logger.info("Webhook MP: firma validada correctamente")
    return True


def procesar_webhook(db: Session, order_id: str | None) -> Optional[dict]:
    """El aviso sólo dispara la consulta a MP; su contenido no se usa para confirmar."""
    if not order_id:
        return None
    orden = db.query(OrdenMercadoPago).filter(OrdenMercadoPago.order_id == str(order_id)).first()
    if not orden:
        logger.info(f"Webhook MP: orden {order_id} no es de este sistema, se ignora")
        return None
    return sincronizar_orden(db, orden)


def crear_sucursal_mp(
    db: Session,
    nombre: str,
    external_id: str,
    street_number: str = "0",
    street_name: str = "",
    city_name: str = "Ciudad",
    state_name: str = "Estado",
    latitude: float = -34.6037,
    longitude: float = -58.3816,
    reference: str = "",
) -> dict:
    """Crea una sucursal en MercadoPago.

    Returns:
        dict con {id, name, external_id, location, etc}
    """
    import requests

    config = get_mercadopago_config(db)

    if not config["enabled"]:
        raise ValueError("MercadoPago no está habilitado")

    if not config["access_token"]:
        raise ValueError("MercadoPago access token no configurado")

    base_url = _get_api_base(config["mode"])

    payload = {
        "name": nombre,
        "external_id": external_id,
        "business_hours": {
            "monday": [{"open": "08:00", "close": "20:00"}],
            "tuesday": [{"open": "08:00", "close": "20:00"}],
            "wednesday": [{"open": "08:00", "close": "20:00"}],
            "thursday": [{"open": "08:00", "close": "20:00"}],
            "friday": [{"open": "08:00", "close": "20:00"}],
            "saturday": [{"open": "09:00", "close": "14:00"}],
        },
        "location": {
            "street_number": street_number,
            "street_name": street_name,
            "city_name": city_name,
            "state_name": state_name,
            "latitude": latitude,
            "longitude": longitude,
            "reference": reference,
        },
    }

    headers = {
        "Authorization": f"Bearer {config['access_token']}",
        "Content-Type": "application/json",
    }

    user_id = config.get("user_id") or _get_mp_user_id(db)
    if not user_id:
        raise ValueError("No se pudo obtener el user_id de MercadoPago")

    logger.info(f"Creando sucursal MP: {nombre}, external_id={external_id}")

    try:
        response = requests.post(
            f"{base_url}/users/{user_id}/stores",
            headers=headers,
            json=payload,
            timeout=30,
        )
    except requests.RequestException as e:
        logger.error(f"Error de conexión a MercadoPago: {e}")
        raise ValueError(f"Error de conexión a MercadoPago: {e}")

    if response.status_code not in (200, 201):
        logger.error(f"MP API error: {response.status_code} - {response.text}")
        raise ValueError(f"Error de MercadoPago: {response.status_code} - {response.text[:200]}")

    data = response.json()
    logger.info(f"Sucursal MP creada: {data}")

    return data


def crear_caja_mp(
    db: Session,
    nombre: str,
    store_id: int,
    external_store_id: str,
    external_id: str,
    fixed_amount: bool = True,
    category: int = 621102,
) -> dict:
    """Crea una caja (POS) en MercadoPago.

    Args:
        store_id: ID de la sucursal creada previamente
        external_id: ID único para esta caja (ej: "MI_CAJA_001")
        fixed_amount: True para que el monto sea prefijado por el vendedor

    Returns:
        dict con {id, qr, status, etc}
    """
    import requests

    config = get_mercadopago_config(db)

    if not config["enabled"]:
        raise ValueError("MercadoPago no está habilitado")

    if not config["access_token"]:
        raise ValueError("MercadoPago access token no configurado")

    base_url = _get_api_base(config["mode"])

    payload = {
        "name": nombre,
        "fixed_amount": fixed_amount,
        "store_id": store_id,
        "external_store_id": external_store_id,
        "external_id": external_id,
        "category": category,
    }

    headers = {
        "Authorization": f"Bearer {config['access_token']}",
        "Content-Type": "application/json",
    }

    logger.info(f"Creando caja MP: {nombre}, store_id={store_id}, external_id={external_id}")

    try:
        response = requests.post(
            f"{base_url}/pos",
            headers=headers,
            json=payload,
            timeout=30,
        )
    except requests.RequestException as e:
        logger.error(f"Error de conexión a MercadoPago: {e}")
        raise ValueError(f"Error de conexión a MercadoPago: {e}")

    if response.status_code not in (200, 201):
        logger.error(f"MP API error: {response.status_code} - {response.text}")
        raise ValueError(f"Error de MercadoPago: {response.status_code} - {response.text[:200]}")

    data = response.json()
    logger.info(f"Caja MP creada: {data}")

    return data


def _get_mp_user_id(db: Session) -> Optional[str]:
    """Obtiene el user_id de MercadoPago desde la config o haciendo un request."""
    user_id = config_service.get_config(db, "mercadopago_user_id")
    if user_id:
        return user_id

    import requests
    config = get_mercadopago_config(db)

    if not config["access_token"]:
        return None

    base_url = _get_api_base(config["mode"])
    headers = {
        "Authorization": f"Bearer {config['access_token']}",
    }

    try:
        response = requests.get(
            f"{base_url}/users/me",
            headers=headers,
            timeout=15,
        )
        if response.status_code == 200:
            data = response.json()
            user_id = str(data.get("id", ""))
            if user_id:
                config_service.set_config(db, "mercadopago_user_id", user_id, "User ID de MercadoPago")
                return user_id
    except Exception:
        pass

    return None
