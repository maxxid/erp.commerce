export function aNumero(valor) {
  if (typeof valor === 'number') return Number.isFinite(valor) ? valor : 0
  let s = String(valor ?? '').replace(/[^\d.,]/g, '')
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
  else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '')
  return parseFloat(s) || 0
}

export function redondear(valor, decimales = 2) {
  const f = 10 ** decimales
  return Math.round((Number(valor) || 0) * f) / f
}

export function formatoPeso(peso) {
  return `${(Number(peso) || 0).toLocaleString('es-AR', { maximumFractionDigits: 3 })} kg`
}

export function textoOferta(oferta) {
  if (!oferta) return ''
  if (oferta.tipo === 'porcentaje') return `${oferta.valor}% OFF`
  if (oferta.tipo === 'monto_fijo') return `$${oferta.valor} OFF`
  return '2x1'
}
