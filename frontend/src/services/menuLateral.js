// Registro de metadatos de cada link del menú (icono, etiqueta, roles, muted).
// La configuración persistida solo guarda la referencia (path `to`) y el orden;
// icono/etiqueta/roles se resuelven acá para no duplicar datos.
export const LINK_META = {
  '/dashboard': { icon: 'fa-chart-pie', label: 'Dashboard' },
  '/pos': { icon: 'fa-cash-register', label: 'POS de Ventas' },
  '/pos2': { icon: 'fa-bolt', label: 'POS de Ventas 2' },
  '/products': { icon: 'fa-boxes-stacked', label: 'Productos' },
  '/etiquetas-precios': { icon: 'fa-tag', label: 'Etiquetas' },
  '/caja': { icon: 'fa-vault', label: 'Arqueos y Caja', roles: ['admin', 'cajero'] },
  '/ventas': { icon: 'fa-receipt', label: 'Ventas' },
  '/calendario': { icon: 'fa-calendar', label: 'Calendario' },
  '/compras': { icon: 'fa-truck-ramp-box', label: 'Compras / Stock', roles: ['admin', 'encargado', 'repositor'] },
  '/precios-online': { icon: 'fa-globe', label: 'Precios Online', roles: ['admin', 'encargado', 'repositor'] },
  '/proveedores': { icon: 'fa-industry', label: 'Proveedores', roles: ['admin', 'encargado', 'repositor'] },
  '/clientes': { icon: 'fa-address-book', label: 'Clientes y Ctas. Ctes', roles: ['admin', 'encargado'] },
  '/backups': { icon: 'fa-cloud-arrow-up', label: 'Respaldos', roles: ['admin', 'encargado'], muted: true },
  '/facturacion': { icon: 'fa-file-invoice', label: 'Facturación', roles: ['admin', 'encargado'], muted: true },
  '/usuarios': { icon: 'fa-users-gear', label: 'Usuarios', roles: ['admin'], muted: true },
  '/reportes': { icon: 'fa-chart-line', label: 'Reportes', roles: ['admin', 'encargado'], muted: true },
  '/recategorizar': { icon: 'fa-wand-magic-sparkles', label: 'Recategorizar', roles: ['admin', 'encargado'], muted: true },
  '/licencias': { icon: 'fa-key', label: 'Licencias', roles: ['admin'], muted: true },
  '/ajustes': { icon: 'fa-sliders', label: 'Ajustes', roles: ['admin'], muted: true },
  '/auditoria': { icon: 'fa-shield-halved', label: 'Auditoría', roles: ['admin'], muted: true },
  '/cobrar': { icon: 'fa-mobile-screen', label: 'Cobro Móvil' },
  '/cargar-mercaderia': { icon: 'fa-box-open', label: 'Cargar Mercadería' },
  '/control-stock': { icon: 'fa-clipboard-list', label: 'Control Stock' },
  '/sectores': { icon: 'fa-location-dot', label: 'Sectores', roles: ['admin', 'encargado', 'repositor'] },
}

export const DEFAULT_BLOCKS = [
  { type: 'link', to: '/dashboard' },
  { type: 'link', to: '/pos' },
  { type: 'link', to: '/pos2' },
  { type: 'link', to: '/products' },
  { type: 'link', to: '/etiquetas-precios' },
  { type: 'link', to: '/caja' },
  { type: 'link', to: '/ventas' },
  { type: 'link', to: '/calendario' },
  { type: 'link', to: '/compras' },
  { type: 'link', to: '/precios-online' },
  { type: 'link', to: '/proveedores' },
  { type: 'link', to: '/clientes' },
  { type: 'separator' },
  { type: 'subtitle', text: 'Gestión' },
  { type: 'link', to: '/backups' },
  { type: 'link', to: '/facturacion' },
  { type: 'link', to: '/usuarios' },
  { type: 'link', to: '/reportes' },
  { type: 'link', to: '/recategorizar' },
  { type: 'link', to: '/licencias' },
  { type: 'link', to: '/ajustes' },
  { type: 'link', to: '/auditoria' },
  { type: 'separator' },
  { type: 'subtitle', text: 'Vista Móvil' },
  { type: 'link', to: '/cobrar' },
  { type: 'link', to: '/cargar-mercaderia' },
  { type: 'link', to: '/control-stock' },
  { type: 'link', to: '/sectores' },
]

// Un menú guardado antes de registrar `conocidos` no pudo incluir estas pantallas.
const POSTERIORES = ['/pos2']

// Suma al menú guardado las pantallas que no existían cuando se guardó, junto a
// la que las precede en el orden original. Las que el dueño quitó no vuelven.
export function armarMenu(res) {
  if (!Array.isArray(res?.blocks) || !res.blocks.length) return DEFAULT_BLOCKS
  const menu = [...res.blocks]
  const esNueva = Array.isArray(res.conocidos)
    ? to => !res.conocidos.includes(to)
    : to => POSTERIORES.includes(to)
  const posicion = to => menu.findIndex(b => b.to === to)
  const links = DEFAULT_BLOCKS.filter(b => b.type === 'link').map(b => b.to)
  links.forEach((to, i) => {
    if (posicion(to) >= 0 || !esNueva(to)) return
    const previa = links.slice(0, i).reverse().find(p => posicion(p) >= 0)
    menu.splice(previa ? posicion(previa) + 1 : 0, 0, { type: 'link', to })
  })
  return menu
}
