// Los medios con los que el backend acepta cobrar una venta.
export const MEDIOS_VENTA = [
  { value: 'efectivo', label: 'Efectivo' },
  { value: 'debito', label: 'Débito' },
  { value: 'credito', label: 'Crédito' },
  { value: 'transferencia', label: 'Transferencia' },
  { value: 'mercadopago_qr', label: 'MercadoPago QR' },
  { value: 'qr_interop', label: 'QR BCRA' },
  { value: 'mercadopago_pos', label: 'MercadoPago POS' },
  { value: 'smartpoint', label: 'SmartPoint' },
  { value: 'cta_corriente', label: 'Cuenta corriente' },
]

export function etiquetaMedio(valor) {
  return MEDIOS_VENTA.find(m => m.value === valor)?.label || valor || 'Sin medio'
}
