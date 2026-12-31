import { flushSync } from 'react-dom'

// Lo que llega antes de que el navegador saque la foto entra en el mismo fundido (al entrar, sesión y ruta).
let cola: (() => void)[] = []

/** Cambia de pantalla con el fundido del navegador. Sin soporte o con movimiento reducido, cambia como siempre. */
export function transicion(cambio: () => void) {
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return cambio()
  if (cola.push(cambio) > 1) return
  // Si llega otro cambio antes de terminar, el navegador saltea este: el DOM se actualiza igual.
  document.startViewTransition(() => {
    const cambios = cola
    cola = []
    flushSync(() => cambios.forEach((c) => c()))
  }).ready.catch(() => undefined)
}
