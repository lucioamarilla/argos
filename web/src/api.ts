import { useEffect, useState } from 'react'

export type Estado = 'alerta' | 'desactualizado' | 'no_lo_se' | 'sin_fallas_conocidas'
export const ESTADOS: Estado[] = ['alerta', 'desactualizado', 'no_lo_se', 'sin_fallas_conocidas']
export type PorEstado = Record<Estado, number>

export type Empresa = { empresa_id: string; nombre: string }
export type Ref = { equipo_id: string; nombre: string }
export type Accion = {
  producto: string; nombre: string; estado: Estado; equipos: Ref[]; grupos: string[]
}
export type Sistema = {
  nombre: string | null; version: string | null
  soporte: 'con_soporte' | 'sin_soporte' | 'no_lo_se'; explicacion: string; aviso: string
}
export type Equipo = Ref & {
  estado: Estado; programas: Record<string, Estado>; sistema: Sistema
}
export type Fuente = {
  fuente_id: string; nombre: string; ultimo_exito: string | null
  cobertura_desde: string | null; al_dia?: boolean
}
export type GrupoCorto = {
  grupo_id: string; nombre: string; equipos_total: number; por_estado: PorEstado
}
type Totales = {
  equipos_total: number; por_estado: PorEstado; sin_soporte: number; acciones: Accion[]
  no_reconocidos: { nombre: string; instalaciones: number }[]; cobertura: Fuente[]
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
  grupo_id: string; grupo: string; fecha_inventario: string | null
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

export type Afectado = Ref & { programas: { nombre: string; version: string | null }[] }
export type RespuestaCve = {
  estado: 'encontrada' | 'no_encontrada' | 'buscando' | 'no_lo_se'
  cve: string; motivo?: string; en_kev?: boolean; epss?: number | null; fuentes?: string[]
  detalle?: { descripcion?: string; publicada?: string | null } | null
  impacto: {
    afecta: 'si' | 'no' | 'no_lo_se'; productos: string[]; motivos: string[]
    afectados: Afectado[]; sin_confirmar: Afectado[]
  }
}

export async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(ruta, opciones)
  } catch {
    throw new Error('No se pudo conectar con Argos.')
  }
  const cuerpo = await respuesta.json().catch(() => null)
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
