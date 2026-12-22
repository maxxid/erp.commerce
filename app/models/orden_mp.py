"""Orden de cobro generada en MercadoPago (QR o terminal Point) para una venta."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base


class OrdenMercadoPago(Base):
    __tablename__ = "ordenes_mercadopago"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(64), unique=True, nullable=False, index=True)
    external_reference = Column(String(64), nullable=False)
    venta_id = Column(Integer, ForeignKey("ventas.id"), nullable=False, index=True)

    medio_pago = Column(String(30), nullable=False)
    monto = Column(Float, nullable=False)
    descuento = Column(Float, nullable=False, default=0.0)

    # Último estado informado por MP: created | processed | canceled | expired | refunded
    estado = Column(String(30), nullable=False, default="created")
    detalle = Column(String(60), nullable=True)

    # Qué pasó con la venta al acreditarse: NULL = sin registrar | registrada | conflicto | fallo
    registro = Column(String(20), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    venta = relationship("Venta")
