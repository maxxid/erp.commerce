// Índice de Ajustes: agrupado por la tarea del negocio, no por el módulo del sistema.
// `buscar` son las palabras con las que alguien buscaría la sección sin saber su nombre.
export const GRUPOS = [
  {
    titulo: 'Ventas',
    secciones: [
      { id: 'venta', titulo: 'Pantalla de venta', descripcion: 'Cómo abre el POS y con qué medios de pago se puede cobrar.', buscar: 'pos medios de pago efectivo tarjeta grilla lista panel estadisticas' },
      { id: 'carritos', titulo: 'Carritos fijos', descripcion: 'Carritos que están siempre abiertos en el POS. Si alguien los borra o renombra, vuelven al recargar.', buscar: 'mostrador mesa pos' },
      { id: 'recargas', titulo: 'Recargas de saldo', descripcion: 'Cuánto se carga por unidad, cuánto cobra el negocio y de qué cuenta sale el dinero.', buscar: 'sube celular adicional servicio egreso' },
    ],
  },
  {
    titulo: 'Caja',
    secciones: [
      { id: 'cierre-caja', titulo: 'Cierre automático', descripcion: 'Qué pasa si la caja queda abierta al terminar el día.', buscar: 'caja hora cambio de dia conciliar' },
      { id: 'efectivo', titulo: 'Billetes y monedas', descripcion: 'Los valores que aparecen en el contador de efectivo al abrir, cerrar o arquear la caja.', buscar: 'denominaciones contador arqueo' },
    ],
  },
  {
    titulo: 'Cobros digitales',
    secciones: [
      { id: 'mercadopago', titulo: 'MercadoPago', descripcion: 'QR y terminal Point conectados a tu cuenta.', buscar: 'qr point smart token webhook sucursal terminal' },
      { id: 'qr-interoperable', titulo: 'QR para cualquier billetera', descripcion: 'Un QR que se paga desde cualquier billetera o banco. El importe llega por transferencia inmediata.', buscar: 'interoperable bcra cbu cvu modo brubank' },
      { id: 'transferencias', titulo: 'Transferencias', descripcion: 'La cuenta que se le muestra al cliente cuando paga por transferencia.', buscar: 'banco bancarios alias titular cbu' },
    ],
  },
  {
    titulo: 'Facturación',
    secciones: [
      { id: 'arca', titulo: 'Conexión con ARCA', descripcion: 'Con qué servicio, CUIT y punto de venta se emiten las facturas electrónicas.', buscar: 'afip certificado csr cuit punto de venta sistemas360 clave' },
      { id: 'negocio', titulo: 'Datos del negocio', descripcion: 'Lo que sale impreso en las facturas como emisor.', buscar: 'razon social domicilio iva ingresos brutos empresa' },
      { id: 'factura-automatica', titulo: 'Factura automática', descripcion: 'Con qué medios de pago la factura sale sola al cobrar. En el resto se emite a mano desde el ticket.', buscar: 'electronica medio de pago' },
    ],
  },
  {
    titulo: 'Avisos y extras',
    secciones: [
      { id: 'avisos', titulo: 'Campana de avisos', descripcion: 'Stock bajo, caja abierta, lotes y licencia por vencer, en la campana de arriba.', buscar: 'notificaciones stock bajo lectura' },
      { id: 'telegram', titulo: 'Avisos por Telegram', descripcion: 'El faltante de stock y el estado de los respaldos, en tu canal.', buscar: 'bot token chat respaldo backup alertas resumen' },
      { id: 'ia', titulo: 'Inteligencia artificial', descripcion: 'El proveedor que se usa para sugerir categorías y otras ayudas.', buscar: 'ia api key modelo proveedor groq' },
      { id: 'colores', titulo: 'Colores de categorías', descripcion: 'El color con el que se reconoce cada categoría en Productos, en Recategorizar y en POS 2.', buscar: 'rubro paleta' },
    ],
  },
]

export const SECCIONES = GRUPOS.flatMap(g => g.secciones)

export const PROVINCIAS = [
  'Buenos Aires', 'Capital Federal', 'Catamarca', 'Chaco', 'Chubut', 'Corrientes', 'Córdoba',
  'Entre Ríos', 'Formosa', 'Jujuy', 'La Pampa', 'La Rioja', 'Mendoza', 'Misiones', 'Neuquén',
  'Río Negro', 'Salta', 'San Juan', 'San Luis', 'Santa Cruz', 'Santa Fe', 'Santiago del Estero',
  'Tierra del Fuego', 'Tucumán',
].map(p => ({ value: p, label: p }))
