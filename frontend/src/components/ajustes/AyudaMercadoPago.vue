<script setup>
import BaseModal from '@/components/ui/BaseModal.vue'

const abierto = defineModel({ type: Boolean, default: false })
const vista = defineModel('vista', { type: String, default: 'alta' })

const webhookUrl = `${window.location.origin}/api/pagos/mercadopago/webhook`

const VISTAS = [
  { id: 'alta', label: 'Alta paso a paso', icon: 'fa-list-ol' },
  { id: 'errores', label: 'Algo falla', icon: 'fa-screwdriver-wrench' }
]

const PASOS = [
  {
    titulo: 'Copiá el Access Token de producción',
    texto: 'Cerrá sesión en MercadoPago si estabas con un usuario de prueba y entrá con la cuenta que va a recibir la plata. Después: Tus integraciones → tu aplicación → Credenciales de producción. Si te lo pide, activalas. Ojo: los usuarios TESTUSER también tienen Credenciales de producción, pero con esas no podés cobrar de verdad.',
    link: { href: 'https://www.mercadopago.com.ar/developers/panel/app', label: 'Abrir Tus integraciones' }
  },
  {
    titulo: 'Cargalo acá y guardá',
    texto: 'Poné MercadoPago en Habilitado, el Entorno en Producción y pegá el Access Token. Abajo aparece el número de la cuenta dueña del token: si es el mismo que antes, sigue siendo la misma cuenta. Después tocá Guardar.'
  },
  {
    titulo: 'Creá la sucursal y después la caja',
    texto: 'Las que se crearon con otra cuenta no sirven: hay que crearlas de nuevo.'
  },
  {
    titulo: 'Elegí el Modo QR y guardá',
    texto: 'Híbrido si vas a tener un QR impreso en el mostrador: recibe el importe de cada venta. Dinámico si solo vas a mostrar el QR en pantalla.'
  },
  {
    titulo: 'Imprimí el QR de la caja',
    texto: 'Solo en modo Híbrido. Lo encontrás en el recuadro Sucursal y caja en uso. Si tenías uno impreso de antes, tiralo.'
  },
  {
    titulo: 'Tocá Revisar conexión',
    texto: 'Tiene que decir "Cuenta real" y que la caja existe en esta cuenta.'
  },
  {
    titulo: 'Hacé una venta chica de prueba',
    texto: 'Pagala desde otra cuenta de MercadoPago: nadie puede pagarse a sí mismo.'
  }
]

const ERRORES = [
  {
    titulo: 'El cliente ve el importe, pero al pagar le da error',
    causa: 'El Access Token es de una cuenta de prueba, o el que paga es el dueño de la cuenta que cobra.',
    solucion: 'Tocá Revisar conexión. Si dice "Cuenta de PRUEBA", hacé el alta con el token de producción de tu cuenta real. Si dice "Cuenta real", pagá desde otra cuenta.'
  },
  {
    titulo: 'Cargué el token de producción y sigue diciendo Cuenta de PRUEBA',
    causa: 'Es el token de producción del usuario de prueba, no el de tu cuenta real.',
    solucion: 'Cerrá sesión en MercadoPago, entrá con tu cuenta real y copiá el token de ahí. El número que aparece debajo del Access Token tiene que cambiar.'
  },
  {
    titulo: 'Al leer el QR impreso dice que se está preparando la venta',
    causa: 'El QR impreso no está recibiendo el importe.',
    solucion: 'Primero tocá Cobrar en el sistema y después que el cliente escanee. Si sigue igual, elegí Modo QR Híbrido, guardá y revisá que el QR impreso sea el de la caja configurada acá.'
  },
  {
    titulo: 'MercadoPago respondió 401',
    causa: 'El Access Token está mal copiado o ya no es válido.',
    solucion: 'Copialo de nuevo desde Credenciales de producción, sin espacios, y guardá.'
  },
  {
    titulo: 'La caja no existe en esta cuenta',
    causa: 'La caja se creó con otra cuenta o el External POS ID está mal escrito.',
    solucion: 'Creá de nuevo la sucursal y la caja, e imprimí el QR nuevo.'
  },
  {
    titulo: 'No se puede crear la sucursal o la caja',
    causa: 'El ID Externo ya está usado, o MercadoPago rechaza algún dato.',
    solucion: 'Leé el motivo que aparece en el aviso. Si es por el ID, probá con otro, por ejemplo SUC002 o CAJA002.'
  },
  {
    titulo: 'El cliente pagó y la venta no se confirmó',
    causa: 'El sistema todavía no consultó ese pago.',
    solucion: 'No cobres de nuevo. Tocá Revisar conexión: consulta los últimos 5 cobros y registra los que estén pagados. Si aparece un aviso en el cobro, revisá esa venta en Ventas.'
  },
  {
    titulo: 'El cobro venció sin pagarse',
    causa: 'Cada cobro dura 15 minutos.',
    solucion: 'Volvé a tocar Cobrar para generar otro.'
  },
  {
    titulo: 'La terminal Point no recibe el cobro',
    causa: 'Falta el ID de la terminal, está mal escrito o no está en modo PDV.',
    solucion: 'Cargalo con el formato MODELO__SERIE (con dos guiones bajos) y poné la terminal en modo PDV (integrado).'
  },
  {
    titulo: 'No se pudo conectar con MercadoPago',
    causa: 'El servidor se quedó sin internet o MercadoPago no responde.',
    solucion: 'Esperá un minuto y tocá Revisar conexión.'
  }
]
</script>

<template>
  <BaseModal v-model="abierto" title="Ayuda de MercadoPago" size="2xl">
    <div class="grid grid-cols-2 gap-1 p-1 mb-5 rounded-lg bg-slate-100 dark:bg-slate-800">
      <button
        v-for="v in VISTAS"
        :key="v.id"
        type="button"
        :aria-pressed="vista === v.id"
        :class="['min-h-11 px-2 rounded-md text-sm font-semibold transition-colors', vista === v.id
          ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm'
          : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200']"
        @click="vista = v.id"
      >
        <i :class="['fa-solid mr-1.5', v.icon]"></i>{{ v.label }}
      </button>
    </div>

    <div v-if="vista === 'alta'">
      <p class="text-sm text-slate-600 dark:text-slate-300 mb-4">
        Seguí estos pasos en un alta nueva y también cada vez que cambies de cuenta de MercadoPago.
      </p>
      <ol class="space-y-4">
        <li v-for="(p, i) in PASOS" :key="p.titulo" class="flex gap-3">
          <span class="shrink-0 w-6 h-6 rounded-full bg-brand-600 text-white text-xs font-bold flex items-center justify-center">{{ i + 1 }}</span>
          <div class="min-w-0">
            <p class="text-sm font-semibold text-slate-900 dark:text-white">{{ p.titulo }}</p>
            <p class="text-sm text-slate-600 dark:text-slate-300 mt-0.5">{{ p.texto }}</p>
            <a
              v-if="p.link"
              :href="p.link.href"
              target="_blank"
              rel="noopener noreferrer"
              class="inline-block py-1 text-sm font-semibold text-brand-600 dark:text-brand-400 hover:underline"
            >
              {{ p.link.label }} <i class="fa-solid fa-arrow-up-right-from-square text-xs ml-0.5"></i>
            </a>
          </div>
        </li>
      </ol>

      <div class="mt-5 pt-4 border-t border-slate-200 dark:border-slate-700 space-y-4 text-sm text-slate-600 dark:text-slate-300">
        <div>
          <p class="font-semibold text-slate-900 dark:text-white">Opcional: avisos automáticos (webhook)</p>
          <p class="mt-0.5">En tu aplicación: Webhooks → Configurar notificaciones → Modo producción. Elegí el evento Order, pegá esta dirección y copiá la clave secreta en Webhook Secret. La dirección tiene que empezar con https.</p>
          <code class="block mt-2 p-2 rounded bg-slate-100 dark:bg-slate-800 text-xs break-all select-all">{{ webhookUrl }}</code>
        </div>
        <div>
          <p class="font-semibold text-slate-900 dark:text-white">Para probar sin plata real</p>
          <p class="mt-0.5">En Cuentas de prueba creá un vendedor y un comprador. El token tiene que ser del vendedor, y se paga entrando a MercadoPago con el comprador. Tienen que ser dos cuentas distintas.</p>
        </div>
        <p>
          <i class="fa-solid fa-lock mr-1"></i>No compartas el Access Token por chat ni por mail: da acceso a la cuenta de MercadoPago.
        </p>
      </div>
    </div>

    <div v-else>
      <p class="text-sm text-slate-600 dark:text-slate-300 mb-4">
        Empezá por el botón Revisar conexión, que detecta los problemas más comunes. Después buscá acá lo que te pasa.
      </p>
      <div class="divide-y divide-slate-200 dark:divide-slate-700 border-y border-slate-200 dark:border-slate-700">
        <details v-for="e in ERRORES" :key="e.titulo" class="group">
          <summary class="flex items-center justify-between gap-3 min-h-11 py-2 cursor-pointer list-none [&::-webkit-details-marker]:hidden text-sm font-semibold text-slate-900 dark:text-white">
            {{ e.titulo }}
            <i class="fa-solid fa-chevron-down text-xs text-slate-400 transition-transform group-open:rotate-180"></i>
          </summary>
          <div class="pb-3 space-y-1 text-sm text-slate-600 dark:text-slate-300">
            <p><strong>Por qué pasa:</strong> {{ e.causa }}</p>
            <p><strong>Qué hacer:</strong> {{ e.solucion }}</p>
          </div>
        </details>
      </div>
    </div>
  </BaseModal>
</template>
