import { TEXTOS } from './textos'

/** El texto en español es la clave: si falta en el diccionario, no compila. */
export type Clave = keyof typeof TEXTOS

export const IDIOMAS = { es: 'Español', en: 'English', pt: 'Português' }
export type Idioma = keyof typeof IDIOMAS
const LOCALES: Record<Idioma, string> = { es: 'es-AR', en: 'en-GB', pt: 'pt-BR' }

// La cookie es la que lee la API para mensajes, correos y reportes.
const guardado = document.cookie.match(/(?:^|; )argos_idioma=(es|en|pt)/)?.[1] as Idioma | undefined
let actual: Idioma = guardado ?? 'es'
document.documentElement.lang = actual

export const idioma = () => actual
export const locale = () => LOCALES[actual]

export function fijarIdioma(nuevo: Idioma) {
  actual = nuevo
  document.cookie = `argos_idioma=${nuevo}; path=/; max-age=31536000; samesite=lax`
  document.documentElement.lang = nuevo
}

export function t(clave: Clave, valores?: Record<string, string | number>): string {
  const texto: string = actual === 'es' ? clave : TEXTOS[clave][actual === 'en' ? 0 : 1]
  return valores ? texto.replace(/\{(\w+)\}/g, (todo, k) => String(valores[k] ?? todo)) : texto
}

/** `corto`: solo la sigla, para que entre en la cabecera. */
export function SelectorIdioma({ alElegir, corto = false }: { alElegir: (i: Idioma) => void; corto?: boolean }) {
  return (
    <select className="idioma" aria-label="Idioma / Language" value={actual} onChange={(e) => alElegir(e.target.value as Idioma)}>
      {Object.entries(IDIOMAS).map(([id, nombre]) => <option key={id} value={id}>{corto ? id.toUpperCase() : nombre}</option>)}
    </select>
  )
}
