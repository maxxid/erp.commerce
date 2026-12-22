# MercadoPago QR - Integración

> **Instrucción para el Agente:** Referencia de setup, flujo y troubleshooting de MercadoPago QR. Leer solo si la tarea toca pagos MP, webhooks o configuración de sucursal/caja. No leer por defecto.

## Estado actual (dic 2026)

- Órdenes QR (dinámica e híbrida) y terminal Point por `v1/orders`, guardadas en `ordenes_mercadopago`.
- La venta se confirma **sólo** si MP informa la orden como `processed`. El webhook y la pantalla nada más disparan esa consulta.
- Cancelar en pantalla cancela la orden en MP.
- Ajustes → MercadoPago → **Revisar conexión** muestra tipo de cuenta, caja, modo QR y últimos cobros.
- **Falta:** probar con un pago real y con una terminal Point.

---

## Credenciales Sandbox Argentina

```
Access Token:  APP_USR-5955167151715353-070316-d60a8b9ca001869914a4eabac88aff66-3517052704
App ID:         5955167151715353
User ID:        3517052704   (es el final del token: así se sabe de qué cuenta es)
```

**Vendedor de prueba** (dueño del token de arriba; no sirve como comprador):
```
Usuario: TESTUSER504932320538588265
Clave:   qatest7
```

---

## Configuración en DB

```sql
mercadopago_enabled=true
mercadopago_access_token=APP_USR-...  (prueba y producción empiezan igual: APP_USR-)
mercadopago_store_id=84383614
mercadopago_external_store_id=SUC0001
mercadopago_external_pos_id=CAJA001
mercadopago_pos_id_qr= (se completa al crear caja)
mercadopago_mode=sandbox
mercadopago_qr_fijo_modo=dinamico (o hibrido)
mercadopago_webhook_secret= (recomendado)
mercadopago_pos_id_smart= (terminal Point: MODELO__SERIE)
```

---

## Webhook

- Evento a activar en el panel: **Order (Mercado Pago)**. Responde 503 si no pudo registrar el pago, para que MP reintente.
- La firma `x-signature` se valida si hay `mercadopago_webhook_secret` (la documentación actual de QR la admite). Sin clave también es seguro: el contenido del aviso no se usa.
- Sin webhook el cobro igual se registra mientras la pantalla de cobro esté abierta.

---

## Endpoints de la API

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/pagos/mercadopago/crear-orden` | Crea orden QR |
| GET | `/api/pagos/mercadopago/orden/{order_id}` | Consulta estado de orden |
| GET | `/api/pagos/mercadopago/venta/{venta_id}` | Consulta el cobro y registra la venta si se pagó |
| POST | `/api/pagos/mercadopago/venta/{venta_id}/cancelar` | Cancela el cobro en MP |
| POST | `/api/pagos/mercadopago/crear-orden-pos` | Envía el cobro a la terminal Point |
| GET | `/api/pagos/mercadopago/diagnostico` | Revisa la configuración (admin) |
| POST | `/api/pagos/mercadopago/crear-sucursal` | Crea sucursal en MP |
| POST | `/api/pagos/mercadopago/crear-caja` | Crea caja/POS en MP |
| POST | `/api/pagos/mercadopago/webhook` | Recibe webhooks de MP |

---

## Flujo de un pago QR

1. La pantalla crea la venta y llama a `crear-orden` (`venta_id`, `descuento`).
2. El backend cancela órdenes abiertas de esa venta y crea otra con referencia única `venta_{id}_{sufijo}` y montos con dos decimales.
3. En modo híbrido la orden llega también al QR impreso de la caja.
4. La pantalla consulta `GET /mercadopago/venta/{id}` cada 3 s; el webhook dispara lo mismo.
5. Si MP dice `processed`, se confirma la venta una sola vez. Con la caja cerrada queda pendiente y se reintenta.

`ordenes_mercadopago.registro`: `registrada`, `conflicto` (la venta ya no estaba pendiente) o `fallo` (se cortó a mitad de registro; no se reintenta para no duplicar stock).

---

## Troubleshooting

| Síntoma | Causa | Qué hacer |
|---|---|---|
| El QR fijo dice "se está preparando la venta" | Modo Dinámico, o el QR impreso es de otra caja | Modo Híbrido y usar el QR de la caja configurada |
| El QR muestra importe y venta, pero al pagar da error | Vendedor de prueba con comprador real (o al revés), o se paga con la misma cuenta que cobra | Revisar conexión; Access Token de producción, y volver a crear sucursal y caja con esa cuenta |
| "El pago entró, pero falta registrar la venta" | Caja cerrada | Abrir la caja: se registra solo |
| Falta el ID de la terminal Point | `mercadopago_pos_id_smart` sin el formato `MODELO__SERIE` | Copiarlo de la etiqueta de la terminal |

---

## Comandos de Debug

```bash
# Ver webhooks recibidos
sudo journalctl -u erp-comercio -n 100 | grep -i webhook

# Ver errores
sudo journalctl -u erp-comercio -n 50 | grep -i error

# Reiniciar backend
sudo systemctl restart erp-comercio

# Ver config MP en DB
sudo sqlite3 /data/erp/erp_comercio.db "SELECT * FROM configuraciones WHERE clave LIKE 'mercadopago%'"

```

---

## Deploy

```bash
cd /opt/erp-comercio
sudo git pull
sudo systemctl restart erp-comercio
```

**Build frontend (desde Windows local):**
```bash
cd frontend
node scripts/prebuild.cjs
node ./node_modules/vite/bin/vite.js build
git add -A && git commit -m "mensaje" && git push
```

---

## Links Importantes

- [Docs QR Code](https://www.mercadopago.com.ar/developers/es/docs/qr-code/overview)
- [Docs Webhooks](https://www.mercadopago.com.ar/developers/es/docs/your-integrations/notifications/webhooks)
- [Portal Developers](https://www.mercadopago.com.ar/developers/panel/app)
- [Probar webhooks](https://www.mercadopago.com.ar/developers/panel/app) > Webhooks > Simulate notification
