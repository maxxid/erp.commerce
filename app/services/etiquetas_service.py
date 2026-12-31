"""Servicio para etiquetas de precios."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.models.producto import Producto
from app.models.categoria import Categoria
from app.models.sector import Sector
from app.models.configuracion import Configuracion
import json


HISTORIAL_KEY = "historial_etiquetas"
MAX_HISTORIAL = 5


def obtener_productos_para_etiquetar(
    db: Session,
    filtros: "EtiquetasFiltros"
) -> List[Producto]:
    """Obtiene productos que necesitan etiquetado según filtros."""
    from app.schemas.etiquetas import EtiquetasFiltros
    
    query = db.query(Producto).filter(
        Producto.activo == True,
        Producto.precio_venta.isnot(None)
    )
    
    condiciones = []
    
    # desde/hasta llegan como dates (medianoche). Un producto tocado el día
    # "hasta" (casi siempre "hoy") tiene updated_at con hora y quedaba fuera de
    # between(): se usa el día siguiente como bound superior exclusivo.
    hasta_excl = filtros.hasta + timedelta(days=1)
    
    if filtros.incluir_cambios_precio:
        condiciones.append(
            and_(
                or_(
                    Producto.precio_etiqueta.is_(None),
                    Producto.precio_etiqueta != Producto.precio_venta
                ),
                Producto.updated_at >= filtros.desde,
                Producto.updated_at < hasta_excl
            )
        )
    
    if filtros.incluir_nuevos:
        condiciones.append(
            and_(
                Producto.created_at >= filtros.desde,
                Producto.created_at < hasta_excl
            )
        )
    
    if condiciones:
        query = query.filter(or_(*condiciones))
    
    if filtros.solo_con_stock:
        query = query.filter(Producto.stock_actual > 0)
    
    # Filtro por categoría
    if filtros.categoria_id:
        query = query.filter(Producto.categoria_id == filtros.categoria_id)

    # Filtro por sector (dónde se pega la etiqueta)
    if filtros.sector_id:
        query = query.filter(Producto.sector_id == filtros.sector_id)

    query = query.outerjoin(Categoria, Producto.categoria_id == Categoria.id)
    query = query.outerjoin(Sector, Producto.sector_id == Sector.id)

    # Ordenamiento
    if filtros.orden == 'fecha_desc':
        query = query.order_by(Producto.created_at.desc())
    elif filtros.orden == 'fecha_asc':
        query = query.order_by(Producto.created_at.asc())
    elif filtros.orden == 'nombre':
        query = query.order_by(Producto.nombre.asc())
    elif filtros.orden == 'precio_asc':
        query = query.order_by(Producto.precio_venta.asc().nullslast(), Producto.nombre.asc())
    elif filtros.orden == 'precio_desc':
        query = query.order_by(Producto.precio_venta.desc().nullslast(), Producto.nombre.asc())
    elif filtros.orden == 'sector':
        # Agrupa por dónde va colocada la etiqueta: sector, después nombre.
        query = query.order_by(
            Sector.orden.asc().nullslast(),
            Sector.nombre.asc().nullslast(),
            Producto.nombre.asc(),
        )
    elif filtros.orden == 'categoria':
        query = query.order_by(Categoria.nombre.asc().nullslast(), Producto.nombre.asc())
    else:
        query = query.order_by(Categoria.nombre.asc().nullslast(), Producto.nombre.asc())
    
    # Desempate estable: la pantalla pide por páginas y sin esto un empate de
    # fecha/precio podía repetir o saltear productos entre página y página.
    return query.order_by(Producto.id.asc()).all()


@dataclass
class FilaEtiqueta:
    """Una etiqueta a imprimir: un producto suelto o un grupo de variantes.

    Expone los mismos atributos que usa el PDF de un Producto, así que se puede
    dibujar directamente. En los grupos `id` es el del representante.
    """
    id: int
    codigo_barras: str
    nombre: str
    marca: Optional[str]
    descripcion: Optional[str]
    precio_venta: float
    precio_etiqueta: Optional[float]
    tipo_venta: str
    precio_por_kilo: Optional[float]
    categoria_id: Optional[int]
    categoria_nombre: Optional[str]
    sector_id: Optional[int]
    sector_nombre: Optional[str]
    stock_actual: float
    motivo: str
    es_grupo: bool = False
    grupo: Optional[str] = None
    ids: List[int] = field(default_factory=list)
    variantes: List[dict] = field(default_factory=list)
    precios_distintos: bool = False
    sectores_distintos: bool = False
    precio_oferta: Optional[float] = None
    oferta_texto: Optional[str] = None


def _igual(a, b) -> bool:
    return abs(float(a or 0) - float(b or 0)) < 0.005


def _clave_grupo(p: Producto) -> Optional[str]:
    g = (p.grupo_etiqueta or "").strip().lower()
    return g if g and not p.etiqueta_propia else None


def _motivo(p: Producto, filtros) -> str:
    es_nuevo = bool(p.created_at and filtros.desde <= p.created_at.date() <= filtros.hasta)
    es_cambio = bool(
        (p.precio_etiqueta is None or p.precio_etiqueta != p.precio_venta)
        and p.updated_at and filtros.desde <= p.updated_at.date() <= filtros.hasta
    )
    if es_nuevo and es_cambio:
        return 'ambos'
    if es_nuevo:
        return 'nuevo'
    return 'cambio_precio'


def _fila_individual(p: Producto, filtros) -> FilaEtiqueta:
    return FilaEtiqueta(
        id=p.id,
        codigo_barras=p.codigo_barras,
        nombre=p.nombre,
        marca=p.marca,
        descripcion=p.descripcion,
        precio_venta=float(p.precio_venta or 0),
        precio_etiqueta=float(p.precio_etiqueta) if p.precio_etiqueta else None,
        tipo_venta=p.tipo_venta,
        precio_por_kilo=float(p.precio_por_kilo) if p.precio_por_kilo else None,
        categoria_id=p.categoria_id,
        categoria_nombre=p.categoria.nombre if p.categoria else None,
        sector_id=p.sector_id,
        sector_nombre=p.sector.nombre if p.sector else None,
        stock_actual=float(p.stock_actual or 0),
        motivo=_motivo(p, filtros),
        grupo=(p.grupo_etiqueta or '').strip() or None,
        ids=[p.id],
    )


def _cubierto(p: Producto, miembros: List[Producto]) -> bool:
    """True si otra variante del grupo ya tiene impresa una etiqueta con el precio de p."""
    return any(
        q.id != p.id
        and q.precio_etiqueta is not None
        and _igual(q.precio_etiqueta, p.precio_venta)
        and _igual(q.precio_venta, p.precio_venta)
        for q in miembros
    )


def _fila_grupo(restantes: List[Producto], miembros: List[Producto], filtros) -> FilaEtiqueta:
    precio = Counter(round(float(p.precio_venta), 2) for p in restantes).most_common(1)[0][0]
    rep = next(p for p in restantes if _igual(p.precio_venta, precio))
    cubiertos = [m for m in miembros if _igual(m.precio_venta, precio)]
    pendientes_ids = {p.id for p in restantes}
    marcas = {(m.marca or "").strip().lower() for m in miembros}
    motivos = {_motivo(p, filtros) for p in restantes}
    if 'ambos' in motivos or motivos == {'nuevo', 'cambio_precio'}:
        motivo = 'ambos'
    elif motivos == {'nuevo'}:
        motivo = 'nuevo'
    else:
        motivo = 'cambio_precio'
    nombre = (rep.grupo_etiqueta or "").strip()

    return FilaEtiqueta(
        id=rep.id,
        codigo_barras=rep.codigo_barras,
        nombre=nombre,
        marca=rep.marca if len(marcas) == 1 and (rep.marca or "").strip() else None,
        descripcion=nombre,
        precio_venta=float(precio),
        precio_etiqueta=float(rep.precio_etiqueta) if rep.precio_etiqueta else None,
        tipo_venta="unidad",
        precio_por_kilo=None,
        categoria_id=rep.categoria_id,
        categoria_nombre=rep.categoria.nombre if rep.categoria else None,
        sector_id=rep.sector_id,
        sector_nombre=rep.sector.nombre if rep.sector else None,
        stock_actual=float(sum((m.stock_actual or 0) for m in cubiertos)),
        motivo=motivo,
        es_grupo=True,
        grupo=nombre,
        ids=[m.id for m in cubiertos],
        variantes=[
            {
                "id": m.id,
                "nombre": m.nombre,
                "marca": (m.marca or "").strip() or None,
                "codigo_barras": m.codigo_barras,
                "precio_venta": float(m.precio_venta or 0),
                "precio_etiqueta": float(m.precio_etiqueta) if m.precio_etiqueta else None,
                "stock_actual": float(m.stock_actual or 0),
                "pendiente": m.id in pendientes_ids,
                "distinto": not _igual(m.precio_venta, precio),
            }
            for m in sorted(miembros, key=lambda x: (x.nombre or "").lower())
        ],
        precios_distintos=len({round(float(m.precio_venta), 2) for m in miembros}) > 1,
        sectores_distintos=len({m.sector_id for m in miembros}) > 1,
    )


def _ofertas_activas_por_producto(db: Session, producto_ids: List[int]) -> dict:
    """Ofertas vigentes de esos productos, una por producto (la más nueva)."""
    from app.models.oferta import Oferta

    if not producto_ids:
        return {}
    ahora = datetime.now(timezone.utc)
    ofertas = (
        db.query(Oferta)
        .filter(
            Oferta.producto_id.in_(producto_ids),
            Oferta.activo == True,
            Oferta.fecha_inicio <= ahora,
        )
        .filter((Oferta.fecha_fin.is_(None)) | (Oferta.fecha_fin > ahora))
        .order_by(Oferta.created_at.desc())
        .all()
    )
    por_producto = {}
    for o in ofertas:
        por_producto.setdefault(o.producto_id, o)
    return por_producto


def _calcular_precio_oferta(tipo: str, valor, base) -> Optional[float]:
    """Precio que queda tras aplicar la oferta sobre `base`. None si no es un descuento real."""
    if base is None or float(base) <= 0:
        return None
    base = float(base)
    if tipo == "porcentaje":
        precio = base * (1 - (float(valor or 0) / 100.0))
    elif tipo == "monto_fijo":
        precio = base - float(valor or 0)
    elif tipo == "2x1":
        precio = base / 2.0
    else:
        return None
    precio = round(precio, 2)
    if precio <= 0 or precio >= base:
        return None
    return precio


def _texto_oferta(oferta) -> str:
    """Texto corto para el banner de la etiqueta: -20%, -$500, 2x1."""
    if oferta.tipo == "porcentaje":
        return f"-{float(oferta.valor or 0):g}%"
    if oferta.tipo == "monto_fijo":
        monto = f"{float(oferta.valor or 0):,.0f}".replace(",", ".")
        return f"-${monto}"
    if oferta.tipo == "2x1":
        return "2x1"
    return "OFERTA"


def _aplicar_ofertas(db: Session, filas: List[FilaEtiqueta]) -> None:
    """Completa precio_oferta/oferta_texto en las etiquetas individuales.

    Las etiquetas de grupo quedan sin oferta: el grupo muestra un precio común y
    una oferta sobre una sola variante mentiría para el resto (para eso está
    "etiqueta propia", que saca la variante del grupo).
    """
    individuales = [f for f in filas if not f.es_grupo]
    ofertas = _ofertas_activas_por_producto(db, [f.id for f in individuales])
    for f in individuales:
        oferta = ofertas.get(f.id)
        if not oferta:
            continue
        base = f.precio_por_kilo if (f.tipo_venta == "kilo" and f.precio_por_kilo) else f.precio_venta
        precio = _calcular_precio_oferta(oferta.tipo, oferta.valor, base)
        if precio is None:
            continue
        f.precio_oferta = precio
        f.oferta_texto = _texto_oferta(oferta)


def construir_filas_etiquetas(db: Session, filtros: "EtiquetasFiltros") -> List[FilaEtiqueta]:
    """Arma las etiquetas a imprimir: variantes de un grupo salen en una sola fila.

    Una variante pendiente no genera etiqueta si otra del mismo grupo ya la tiene
    impresa con ese mismo precio (se agregó un sabor nuevo a un grupo ya etiquetado).
    """
    pendientes = obtener_productos_para_etiquetar(db, filtros)
    if not filtros.agrupar:
        filas = [_fila_individual(p, filtros) for p in pendientes]
        _aplicar_ofertas(db, filas)
        return filas

    pend_por_clave: dict = {}
    for p in pendientes:
        clave = _clave_grupo(p)
        if clave:
            pend_por_clave.setdefault(clave, []).append(p)

    miembros_por_clave: dict = {}
    if pend_por_clave:
        activos = db.query(Producto).filter(
            Producto.activo == True,
            Producto.etiqueta_propia == False,
            Producto.grupo_etiqueta.isnot(None),
            Producto.precio_venta.isnot(None),
        ).all()
        for m in activos:
            clave = _clave_grupo(m)
            if clave in pend_por_clave:
                miembros_por_clave.setdefault(clave, []).append(m)

    filas: List[FilaEtiqueta] = []
    vistos = set()
    for p in pendientes:
        clave = _clave_grupo(p)
        if not clave:
            filas.append(_fila_individual(p, filtros))
            continue
        if clave in vistos:
            continue
        vistos.add(clave)
        miembros = miembros_por_clave.get(clave) or pend_por_clave[clave]
        restantes = [x for x in pend_por_clave[clave] if not _cubierto(x, miembros)]
        if restantes:
            filas.append(_fila_grupo(restantes, miembros, filtros))
    _aplicar_ofertas(db, filas)
    return filas


def _base_precio_oferta(p: Producto) -> float:
    if p.tipo_venta == "kilo" and p.precio_por_kilo:
        return float(p.precio_por_kilo)
    return float(p.precio_venta or 0)


def obtener_ofertas_pendientes(db: Session) -> List[dict]:
    """Etiquetas de oferta activas cuyo precio de oferta todavía no se imprimió."""
    productos = (
        db.query(Producto)
        .filter(Producto.activo == True, Producto.precio_venta.isnot(None))
        .all()
    )
    ofertas = _ofertas_activas_por_producto(db, [p.id for p in productos])
    filas = []
    for p in productos:
        oferta = ofertas.get(p.id)
        if not oferta:
            continue
        if (p.grupo_etiqueta or "").strip() and not p.etiqueta_propia:
            continue
        precio = _calcular_precio_oferta(oferta.tipo, oferta.valor, _base_precio_oferta(p))
        if precio is None:
            continue
        if p.precio_oferta_etiqueta is not None and _igual(p.precio_oferta_etiqueta, precio):
            continue
        filas.append({
            "id": p.id,
            "nombre": p.nombre,
            "marca": p.marca,
            "codigo_barras": p.codigo_barras,
            "precio_venta": float(p.precio_venta or 0),
            "precio_etiqueta": float(p.precio_etiqueta) if p.precio_etiqueta else None,
            "precio_oferta": precio,
            "oferta_texto": _texto_oferta(oferta),
            "categoria_nombre": p.categoria.nombre if p.categoria else None,
            "sector_nombre": p.sector.nombre if p.sector else None,
            "stock_actual": float(p.stock_actual or 0),
            "es_grupo": False,
            "grupo": (p.grupo_etiqueta or "").strip() or None,
            "ids": [p.id],
            "variantes": 0,
            "precios_distintos": False,
            "diferencia": None,
        })
    filas.sort(key=lambda x: abs((x["precio_venta"] or 0) - (x["precio_oferta"] or 0)), reverse=True)
    return filas


def obtener_pendientes_etiquetado(db: Session) -> dict:
    """Todo lo que hoy necesita etiqueta, sin depender de un rango de fechas.

    El filtro por fecha responde "qué cambió entre el 1 y el 15". Esta bandeja
    responde otra pregunta: "qué me falta etiquetar", y por eso **no tiene
    ventana**: un precio que cambió hace dos meses y nunca se reimprimió sigue
    pendiente hasta que se marque impreso.

    Salen tres grupos:
    - `precio_cambiado`: el precio de venta no coincide con el último impreso.
    - `sin_etiqueta`: nunca se imprimió (producto nuevo o importado sin pasar
      por Etiquetas).
    - `ofertas`: oferta activa cuyo precio de oferta no se imprimió todavía.
      Un producto con oferta pendiente sale solo en `ofertas` (la etiqueta de
      oferta reemplaza a la normal y muestra precio viejo y nuevo).

    Reutiliza `construir_filas_etiquetas`, así una variante cubierta por otra del
    mismo grupo no se cuenta dos veces ni se sugiere sola.
    """
    from datetime import date as _date

    from app.schemas.etiquetas import EtiquetasFiltros

    base = EtiquetasFiltros(
        desde=_date(2000, 1, 1),
        hasta=_date(2999, 12, 31),
        incluir_cambios_precio=True,
        incluir_nuevos=False,
        solo_con_stock=False,
        orden="fecha_desc",
        agrupar=True,
    )
    filas = construir_filas_etiquetas(db, base)
    ofertas = obtener_ofertas_pendientes(db)
    ofertas_ids = {o["id"] for o in ofertas}

    sin_etiqueta = []
    precio_cambiado = []
    for f in filas:
        if not f.es_grupo and f.id in ofertas_ids:
            continue
        grupo = "sin_etiqueta" if f.precio_etiqueta is None else "precio_cambiado"
        fila = {
            "id": f.id,
            "nombre": f.nombre,
            "marca": f.marca,
            "codigo_barras": f.codigo_barras,
            "precio_venta": f.precio_venta,
            "precio_etiqueta": f.precio_etiqueta,
            "categoria_nombre": f.categoria_nombre,
            "sector_nombre": f.sector_nombre,
            "stock_actual": f.stock_actual,
            "es_grupo": f.es_grupo,
            "grupo": f.grupo,
            "ids": f.ids or ([f.id] if not f.es_grupo else []),
            "variantes": len(f.variantes or []),
            "precios_distintos": f.precios_distintos,
            "diferencia": round(
                (f.precio_venta or 0) - (f.precio_etiqueta or 0), 2
            ) if f.precio_etiqueta is not None else None,
        }
        (sin_etiqueta if grupo == "sin_etiqueta" else precio_cambiado).append(fila)

    # Lo que más se movió primero: un aumento de precio es lo que urge pegar.
    precio_cambiado.sort(key=lambda x: abs(x["diferencia"] or 0), reverse=True)

    return {
        "sin_etiqueta": sin_etiqueta,
        "precio_cambiado": precio_cambiado,
        "ofertas": ofertas,
        "totales": {
            "sin_etiqueta": len(sin_etiqueta),
            "precio_cambiado": len(precio_cambiado),
            "ofertas": len(ofertas),
            "total": len(sin_etiqueta) + len(precio_cambiado) + len(ofertas),
            "productos": sum(
                len(x["ids"]) or 1 for x in sin_etiqueta + precio_cambiado + ofertas
            ),
        },
    }


def verificar_stock_cero(productos: List[Producto]) -> List[Producto]:
    """Devuelve productos con stock cero o negativo."""
    return [p for p in productos if (p.stock_actual or 0) <= 0]


def obtener_historial(db: Session) -> List[dict]:
    """Obtiene el historial de impresiones (últimas 5)."""
    config = db.query(Configuracion).filter(Configuracion.clave == HISTORIAL_KEY).first()
    if not config or not config.valor_texto:
        return []
    try:
        return json.loads(config.valor_texto)
    except json.JSONDecodeError:
        return []


def guardar_historial(
    db: Session,
    user_id: int,
    desde: date,
    hasta: date,
    total: int,
    tamano: str,
    borderless: bool
) -> None:
    """Guarda una nueva entrada en el historial (máx 5)."""
    historial = obtener_historial(db)
    
    nueva_entrada = {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "fecha_impresion": datetime.now(timezone.utc).isoformat(),
        "total_etiquetas": total,
        "tamano": tamano,
        "borderless": borderless,
        "usuario_id": user_id,
    }
    
    historial.insert(0, nueva_entrada)
    historial = historial[:MAX_HISTORIAL]
    
    config = db.query(Configuracion).filter(Configuracion.clave == HISTORIAL_KEY).first()
    if not config:
        config = Configuracion(clave=HISTORIAL_KEY, valor="[]", valor_texto="[]")
        db.add(config)
    
    config.valor = str(total)
    config.valor_texto = json.dumps(historial, ensure_ascii=False)
    db.commit()


def marcar_como_impreso(db: Session, productos_ids: List[int], tipo: str = "normal") -> int:
    """Actualiza precio_etiqueta = precio_venta para los productos dados.

    Con tipo="auto" también registra el precio de oferta vigente como impreso
    (precio_oferta_etiqueta) para los productos que tienen una oferta activa.
    """
    ids = list(dict.fromkeys(productos_ids or []))
    productos = db.query(Producto).filter(Producto.id.in_(ids)).all() if ids else []
    ofertas = (
        _ofertas_activas_por_producto(db, [p.id for p in productos])
        if tipo == "auto" else {}
    )
    count = 0
    for p in productos:
        if p.precio_venta is None:
            continue
        p.precio_etiqueta = p.precio_venta
        if tipo == "auto":
            oferta = ofertas.get(p.id)
            if oferta:
                precio = _calcular_precio_oferta(oferta.tipo, oferta.valor, _base_precio_oferta(p))
                if precio is not None:
                    p.precio_oferta_etiqueta = precio
        count += 1
    db.commit()
    return count