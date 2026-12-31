import { useEffect, useState } from 'react'

export type Estado = 'alerta' | 'desactualizado' | 'no_lo_se' | 'sin_fallas_conocidas'
export const ESTADOS: Estado[] = ['alerta', 'desactualizado', 'no_lo_se', 'sin_fallas_conocidas']
export type PorEstado = Record<Estado, number>

export type Rol = 'administrador' | 'lectura'
export type Sesion = { empresa: string; correo: string; nombre: string; rol: Rol; debe_cambiar: boolean; revisor: boolean; csrf: string }
export type Cuenta = {
  cuenta_id: string; nombre: string; correo: string; rol: Rol; activa: boolean
  ultimo_acceso: string | null; soy_yo: boolean
}
export type Solicitud = {
  solicitud_id: string; nombre: string; correo: string; empresa: string
  estado: 'pendiente' | 'aprobada' | 'rechazada'; creada: string; empresa_existe: boolean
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

export async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(ruta, { ...opciones, headers: { 'X-CSRF-Token': csrf, ...opciones?.headers } })
  } catch {
    throw new Error('No se pudo conectar con Argos.')
  }
  const cuerpo = await respuesta.json().catch(() => null)
  if (respuesta.status === 401 && ruta !== '/sesion') dispatchEvent(new Event('sin-sesion'))
  if (cuerpo?.csrf) csrf = cuerpo.csrf
  if (!respuesta.ok) {
    const detalle = cuerpo?.detail
    throw new Error(typeof detalle === 'string' ? detalle : `Error ${respuesta.status}`)
  }
  return cuerpo as T
}

/** Lee una ruta. Al cambiar de ruta descarta lo anterior, para no mostrar datos de otra cosa. */
export function usar<T>(ruta: string) {
  const [r, fijar] = useState<{ ruta: string; datos?: T; error?: string }>({ ruta })
  useEffect(() => {
    let vigente = true
    pedir<T>(ruta).then(
      (datos) => vigente && fijar({ ruta, datos }),
      (e: Error) => vigente && fijar({ ruta, error: e.message }),
    )
    return () => { vigente = false }
  }, [ruta])
  return r.ruta === ruta ? r : { ruta }
}
