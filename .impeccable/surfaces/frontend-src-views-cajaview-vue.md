---
version: 1
slug: "frontend-src-views-cajaview-vue"
primary_target: "frontend/src/views/CajaView.vue"
related_targets: []
---

# Caja y Arqueos — surface brief

- **Target:** `frontend/src/views/CajaView.vue` (+ `components/caja/*` solo si hace falta).
- **Scope:** rediseño de la superficie `/caja` (Caja y Arqueos). Solo frontend: se conservan todos los endpoints, flujos y modales existentes (apertura, cierre, conciliación diferida, contadores, extracciones, pago a proveedor, nuevo movimiento, ajustes, detalle de sesión/día/venta).
- **Mode:** operate (pantalla de trabajo, escritorio y celular, claro y oscuro).
- **Audience:** el cajero que cierra al final del turno (a veces apurado, desde el mostrador o el celular) y el encargado que revisa, concilia y analiza diferencias en oficina.
- **Job:** al entrar, ver el estado de la caja y la acción del momento; con la caja abierta, seguir los movimientos del día y el avance del arqueo/cierre; revisar el historial de sesiones (lista y calendario) y las diferencias de arqueo por rango.
- **Must keep:** resumen (cajón, cuentas digitales, ingresos y egresos del día); diferencias de arqueo con rangos Hoy/Semana/Mes (sobrante, faltante, diferencia neta, sesiones con diferencia, detalle por sesión y medio); historial de caja en lista + calendario con semáforo y conciliación de sesiones auto-cerradas; movimientos del día + Nuevo movimiento (ingreso/egreso, método, afecta caja, egreso externo); cierre con arqueo por medio, extracciones, pago a proveedor y contadores de billetes/transferencias; apertura con último cierre sugerido, saldos por cuenta y retiro inicial; ajustes del tab.
- **States:** caja abierta / cerrada; cargando resumen, movimientos, historial, calendario, diferencias y arqueo; error por bloque con Reintentar; sin movimientos; sin sesiones; sin diferencias; sin medios para arquear; historial con rango personalizado.
- **Constraints:** componentes base del repo, tokens de `DESIGN.md`, `formatCurrency`, textos mínimos legibles (sin `slate-400` informativo ni `text-[10px]` como norma), targets de 44 px en móvil, sin comentarios nuevos, `npm run build` limpio, commit + push al terminar, `MAESTRO.md` §6 actualizado.

## Direction contract

- **THESIS:** Caja y Arqueos es la consola del turno: una banda de estado dice si la caja está abierta, desde cuándo y cuánta plata hay bajo control, con la acción del momento (Cerrar caja / Abrir caja) al lado; alrededor, los movimientos del día, el historial y un riel con el cierre en curso y las diferencias; rechaza la pila de tarjetas colapsables y los cuatro filtros sueltos.
- **OWN-WORLD:** Sistema existente del ERP: fondo slate-50, tarjetas blancas con borde de 1 px y rounded-xl, indigo `#4f46e5` para acción primaria y cajón, esmeralda para caja abierta e ingresos, rojo para egresos y faltantes, ámbar para atención y caja cerrada; montos en JetBrains Mono; banda de estado esmeralda suave; riel derecho de cierre con barra de progreso y filas esperado / real / diferencia.
- **STORY:** Al entrar el operador ve en la banda si la caja está abierta y cuánto hay bajo control; si está abierta sigue con Cerrar caja, mira los movimientos del día y el avance del arqueo; si está cerrada, abre la caja. El encargado revisa el historial (lista o calendario) y las diferencias de arqueo por rango. Nuevo movimiento, contadores, extracciones, pago a proveedor y conciliación siguen en sus modales.
- **FIRST VIEWPORT:** Header con `h1` "Caja y Arqueos", subtítulo, Sincronizar y Ajustes. Banda de estado con punto esmeralda, "Caja abierta", "Desde las 08:12 · hace 6 h", "Total bajo control" en mono grande y botón "Cerrar caja". Tira de 4 KPIs compactos (Cajón, Cuentas digitales, Ingresos, Egresos). Grilla `1fr 372px`: izquierda Movimientos del día (tabla con "+ Nuevo movimiento") e Historial de caja (Lista / Calendario + período); derecha Cierre de caja (progreso "N de M medios cargados", filas esperado / real / diferencia, "Continuar cierre") y Diferencias de arqueo (rangos, sobrante, faltante, neta, sesiones con diferencia).
- **FORM:** Estructura "Consola de caja", posición 5 de 7 en la lista ordenada por resonancia (carta `dealt` elegida por el usuario en la página de decisión); seed:21712406ff429329.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance".
