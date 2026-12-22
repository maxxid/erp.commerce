"""
Import centralizado de todos los modelos.

Importar este módulo garantiza que todos los modelos estén registrados
en Base.metadata antes de crear las tablas.
"""

from app.models.categoria import Categoria
from app.models.producto import Producto
from app.models.sector import Sector
from app.models.cliente import Cliente
from app.models.proveedor import Proveedor
from app.models.proveedor_pago import DeudaProveedor, PagoProveedor
from app.models.usuario import Usuario, Sucursal
from app.models.venta import Venta, VentaItem, VentaItemLote
from app.models.compra import Compra, CompraItem
from app.models.lote import Lote
from app.models.movimiento_stock import MovimientoStock
from app.models.movimiento_caja import MovimientoCaja
from app.models.configuracion import Configuracion
from app.models.denominacion import Denominacion
from app.models.auditoria import Auditoria
from app.models.licencia import Licencia
from app.models.oferta import Oferta
from app.models.factura_electronica import FacturaElectronica
from app.models.recarga import Recarga
from app.models.orden_mp import OrdenMercadoPago
from app.models.notificacion import Notificacion, NotificacionLeida

__all__ = [
    "Categoria",
    "Producto",
    "Sector",
    "Cliente",
    "Proveedor",
    "DeudaProveedor",
    "PagoProveedor",
    "Usuario",
    "Sucursal",
    "Venta",
    "VentaItem",
    "VentaItemLote",
    "Compra",
    "CompraItem",
    "Lote",
    "MovimientoStock",
    "MovimientoCaja",
    "Configuracion",
    "Denominacion",
    "Auditoria",
    "Licencia",
    "Oferta",
    "FacturaElectronica",
    "Recarga",
    "OrdenMercadoPago",
    "Notificacion",
    "NotificacionLeida",
]
