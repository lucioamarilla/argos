import { useEffect, useState } from 'react'
import { idioma, t, type Idioma } from './idioma'

export type Estado = 'alerta' | 'desactualizado' | 'no_lo_se' | 'sin_fallas_conocidas'
export const ESTADOS: Estado[] = ['alerta', 'desactualizado', 'no_lo_se', 'sin_fallas_conocidas']
export type PorEstado = Record<Estado, number>

export type Rol = 'administrador' | 'lectura'
export type Sesion = { empresa: string; correo: string; nombre: string; rol: Rol; debe_cambiar: boolean; csrf: string; idioma: Idioma }
export type Cuenta = {
  cuenta_id: string; nombre: string; correo: string; rol: Rol; activa: boolean
  ultimo_acceso: string | null; soy_yo: boolean
}
export type Ref = { equipo_id: string; nombre: string }
export type Accion = {
  producto: string; nombre: string; estado: Estado; equipos: Ref[]; grupos: string[]
}
export type Sistema = {
  nombre: string | null; version: string | null
  soporte: 'con_soporte' | 'sin_soporte' | 'no_lo_se'; explicacion: string
  titulo: string; estado: Estado; motivos: string[]; reiniciar: boolean
  fallas_total: number; kev_total: number; con_correccion: number; con_pro: number
  fallas?: { cve: string; paquete: string | null; instalada: string; corrige: string | null; en_kev: boolean; epss: number | null; requiere_pro: boolean }[]
}
export type Equipo = Ref & {
  estado: Estado; programas: Record<string, Estado>; sistema: Sistema
}
export type Fuente = {
  ultimo_error: string | null; error_en: string | null
  fuente_id: string; nombre: string; ultimo_exito: string | null
  cobertura_desde: string | null; al_dia?: boolean
}
export type GrupoCorto = {
  grupo_id: string; nombre: string; equipos_total: number; por_estado: PorEstado
}
type Totales = {
  equipos_total: number; por_estado: PorEstado; sin_soporte: number; sin_noticias: number; acciones: Accion[]
  no_reconocidos: { nombre: string; instalaciones: number }[]; cobertura: Fuente[]
}
export type Evento = {
  momento: string; nombre: string; equipos: string[]; fallas: number; en_ataques: number
  tipo: 'inicio' | 'corregido' | 'nueva' | 'cambio' | 'sin_evaluar' | 'retirada' | 'quitado' | 'equipo_nuevo' | 'pendiente'
}
export type HistorialDatos = {
  eventos: Evento[]; semanas: { dia: string; en_ataques: number; equipos: number }[]; cobertura: Fuente[]
}
export type ResumenEmpresa = Totales & { grupos: GrupoCorto[] }
export type ResumenGrupo = Totales & { grupo_id: string; nombre: string; equipos: Equipo[] }

export type Falla = {
  cve: string; corrige: string | null; fuente: string; publicada: string | null
  en_kev: boolean; epss: number | null
}
export type Programa = {
  programa_id: string; nombre: string; producto_nombre: string | null; version: string | null
  estado: Estado; fallas: Falla[]; fallas_total: number; kev_total: number
  inciertas_total: number; sin_correccion: number; actualizar_a: string | null; motivos: string[]
}
export type FichaEquipo = Omit<Equipo, 'programas'> & {
  grupo_id: string; grupo: string; fecha_inventario: string | null; avisos: string[]; visto: string | null; viejo: boolean
  programas: Programa[]; cobertura: Fuente[]
}

export type Revision = {
  equipos: number; equipos_nuevos: number; equipos_actualizados: number; grupos: string[]
  programas_reconocidos: number; avisos_total: number
  avisos: { equipo: string; dicho: string; problema: string }[]
  errores: { fila: number; identificador: string; motivo: string }[]
  equipos_rechazados: string[]
}
export type Cargado = {
  equipos_creados: number; equipos_actualizados: number; equipos_rechazados: string[]
}

export type Afectado = Ref & {
  grupo?: string; programas: { nombre: string; version: string | null; corrige?: string | null }[]
}
export type Ficha = {
  descripcion: string | null; publicada: string | null; gravedad: number | null
  en_kev: boolean; ransomware: boolean | null; kev_agregada: string | null; atacante: string[]
  correcciones: { programa: string; texto: string }[]
  de_donde: { nombre: string; ultimo_exito: string | null }[]
}
export type Reporte = {
  reporte_id: string; grupo_id: string | null; tipo: string; alcance: string; creado: string
}
export type RespuestaCve = {
  estado: 'encontrada' | 'no_encontrada' | 'buscando' | 'no_lo_se'
  cve: string; motivo?: string; en_kev?: boolean; epss?: number | null; fuentes?: string[]
  falta_detalle?: boolean; ficha: Ficha
  impacto: {
    afecta: 'si' | 'no' | 'no_lo_se'; productos: string[]; motivos: string[]
    afectados: Afectado[]; sin_confirmar: Afectado[]
  }
}

// El comprobante contra CSRF vive solo en memoria; la sesión está en una cookie que no se puede leer.
let csrf = ''

/** `estado`: el status HTTP, o 0 si no hubo conexión. */
export class Fallo extends Error {
  estado: number
  constructor(mensaje: string, estado: number) { super(mensaje); this.estado = estado }
}

// Lo ya leído, solo en memoria. La generación evita guardar respuestas pedidas antes de vaciarlo.
const leido = new Map<string, unknown>()
let generacion = 0
export function olvidar() { leido.clear(); generacion++ }

export async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(ruta, { ...opciones, headers: { 'X-CSRF-Token': csrf, ...opciones?.headers } })
  } catch {
    throw new Fallo(t('No se pudo conectar con Argos.'), 0)
  }
  const cuerpo = await respuesta.json().catch(() => null)
  if (respuesta.status === 401 && ruta !== '/sesion') dispatchEvent(new Event('sin-sesion'))
  if (cuerpo?.csrf) csrf = cuerpo.csrf
  if (respuesta.ok && opciones?.method && opciones.method !== 'GET') olvidar()
  if (!respuesta.ok) {
    const detalle = cuerpo?.detail
    throw new Fallo(typeof detalle === 'string' ? detalle : `Error ${respuesta.status}.`, respuesta.status)
  }
  return cuerpo as T
}

// `?v=N` solo fuerza a releer: es la misma cosa.
const base = (ruta: string) => ruta.replace(/\?v=\d+$/, '')
type Lectura<T> = { clave: string; ruta: string; datos?: T; error?: string; fresco?: boolean }

/** Lee una ruta. Mientras vuelve a pedirla muestra lo ya leído de esa misma ruta, marcado como
    `actualizando`. Nunca datos de otra cosa, y si el pedido falla va el error y no lo viejo. */
export function usar<T>(ruta: string) {
  const clave = `${idioma()} ${ruta}`
  const [r, fijar] = useState<Lectura<T>>({ clave: '', ruta: '' })
  // Al cambiar de idioma o releer sirve lo que estaba a la vista, para no desmontar formularios.
  const previo = (v: Lectura<T>) => (leido.get(clave) as T | undefined) ?? (base(v.ruta) === base(ruta) ? v.datos : undefined)
  useEffect(() => {
    let vigente = true
    const nacio = generacion
    fijar((v) => ({ clave, ruta, datos: previo(v) }))
    pedir<T>(ruta).then(
      (datos) => {
        if (nacio === generacion) leido.set(clave, datos)
        if (vigente) fijar({ clave, ruta, datos, fresco: true })
      },
      (e: Error) => {
        leido.delete(clave)
        if (vigente) fijar({ clave, ruta, error: e.message, fresco: true })
      },
    )
    return () => { vigente = false }
  }, [clave])
  const ahora: Lectura<T> = r.clave === clave ? r : { clave, ruta, datos: previo(r) }
  return { datos: ahora.datos, error: ahora.error, actualizando: !ahora.fresco && ahora.datos !== undefined }
}
