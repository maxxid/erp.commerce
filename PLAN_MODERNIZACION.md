# Plan de modernización de pantallas

> **Instrucción para el Agente:** hoja de ruta visual, pantalla por pantalla. Tomar la primera etapa sin tildar, cerrarla entera (build, pruebas, commit, push, deploy) y tildarla acá antes de seguir.

Referencia de estilo: **POS 2** y **Ajustes**, que ya están hechas. No se agregan dependencias ni se cambian funciones: cambia cómo se ve y cómo responde.

## Cómo se mueve la app

El movimiento responde a algo que hizo la persona y muestra qué cambió. Nada se anima de adorno.

| Momento | Efecto |
|---|---|
| Agregar, quitar o reordenar una fila | La fila entra o sale y las demás se acomodan |
| Abrir un detalle o una ventana | Panel que sube (celular) o crece (escritorio), 200 a 320 ms |
| Cambiar de pestaña o período | Contenido que se desliza hacia el lado elegido |
| Guardar o confirmar | El botón muestra el progreso y termina en tilde |
| Cambia un total | El número pasa del valor viejo al nuevo |
| Cargar datos | Silueta con la forma de lo que viene, no una rueda girando |

Con "reducir movimiento" activado en el sistema, todo aparece sin animación.

## Etapas

- [x] **1. Piezas compartidas.** (24/12/2026) `BaseTable` (la usan 13 pantallas), `BaseModal`, un diálogo de confirmación propio y las transiciones comunes.
  - Tabla: filas animadas, error con "Reintentar", "sin resultados" distinto de "vacío", orden con teclado.
  - Ventana: animación de entrada del panel; revisar, porque por el código hoy solo aparecería el fondo.
  - Diálogo que reemplaza los 12 `confirm()` del navegador (Caja 4, POS 4, Backups 2, Ajustes 1, Etiquetas 1).
  - Quitar el velo "Cargando..." que tapa la pantalla 300 ms en cada cambio de página, aunque ya esté cargada.
- [x] **2. Inicio y Ventas.** (24/12/2026) Dashboard: jerarquía de números y avisos accionables. Ventas: filtros en la dirección y detalle en panel lateral.
- [ ] **3. Productos.** Productos, Etiquetas, Recategorizar y Precios online. Edición por secciones, como Ajustes, en vez de una ventana larga.
- [ ] **4. Caja.** Sola, porque maneja plata: abrir, arqueo, retiros y cierre como pasos claros. Los cálculos no se tocan.
- [ ] **5. Compras, Proveedores y Clientes.**
- [ ] **6. Reportes, Calendario y Facturación.** Gráficos legibles, cambio de período animado y pestañas en la dirección.
- [ ] **7. Pantallas del celular.** Cobrar, Cargar mercadería, Control de stock y Sectores, con los paneles y el escáner de POS 2.
- [ ] **8. Administración.** Usuarios, Licencias, Auditoría, Backups e inicio de sesión.

**Fuera del plan:** el POS viejo (`/pos`, 3447 líneas), porque POS 2 cubre el mismo trabajo. Solo recibe las mejoras de la etapa 1 y, desde el 24/12/2026, la barra inferior de POS 2 en el celular.

## Una pantalla está lista cuando

1. Hace todo lo que hacía antes, comprobado usándola.
2. Muestra bien los estados cargando, vacío, sin resultados y error.
3. Se ve bien a 375, 1024 y 1280 px, en claro y oscuro, sin desplazamiento horizontal.
4. Se puede usar con teclado y respeta "reducir movimiento".
5. Los filtros y pestañas sobreviven a recargar y a volver atrás.
6. Pasan los tests y está en producción.
