export const fuentesConocidas = {
  carrefour: { nombre: 'Carrefour', variant: 'info', icon: 'fa-store' },
  vea: { nombre: 'Vea', variant: 'danger', icon: 'fa-store' },
  masonline: { nombre: 'MasOnline', variant: 'success', icon: 'fa-store' },
  supercoco: { nombre: 'Supercoco (experimental)', variant: 'brand', icon: 'fa-store', experimental: true }
}

export function getFuenteInfo(fuente) {
  return fuentesConocidas[String(fuente || '').toLowerCase()] || {
    nombre: fuente || 'Desconocido',
    variant: 'default',
    icon: 'fa-globe'
  }
}

export function nombreFuenteDe(resultado) {
  if (!resultado) return ''
  return resultado.nombre_fuente || getFuenteInfo(resultado.fuente).nombre
}

export function esFuenteExperimental(resultado) {
  if (!resultado) return false
  if (typeof resultado.experimental === 'boolean') return resultado.experimental
  return !!getFuenteInfo(resultado.fuente).experimental
}
