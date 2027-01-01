import { useId, useState } from 'react'
import type { ReactNode } from 'react'
import { ESTADOS, type Estado, type Fuente, type PorEstado } from './api'
import { t, type Clave as Texto } from './idioma'

export const NOMBRE: Record<Estado, Texto> = {
  alerta: 'Falla usada en ataques',
  desactualizado: 'Desactualizado',
  no_lo_se: 'No lo sé',
  sin_fallas_conocidas: 'Sin fallas conocidas',
}

const CONTEO: Record<Estado, Texto> = {
  alerta: 'con fallas usadas en ataques', desactualizado: 'con programas desactualizados',
  no_lo_se: 'no lo sé', sin_fallas_conocidas: 'sin fallas conocidas',
}
export const resumir = (por: PorEstado) => ESTADOS.map((e) => `${por[e]} ${t(CONTEO[e])}`).join(' · ')
export const sistema = (n: string | null) => n ? n[0].toUpperCase() + n.slice(1) : t('sin dato')

/** Sin `conTexto`, el nombre del estado va como etiqueta accesible. */
export function Ojo({ estado, ancho = 34, conTexto = false }:
  { estado: Estado; ancho?: number; conTexto?: boolean }) {
  const contorno = 'M2 20 Q24 2 46 20 Q24 38 2 20 Z'
  const dibujo = (
    <svg className={`ojo ${estado}`} width={ancho} height={ancho * 0.875} viewBox="0 -4 48 42"
      fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"
      {...(conTexto ? { 'aria-hidden': true } : { role: 'img', 'aria-label': t(NOMBRE[estado]) })}>
      {!conTexto && <title>{t(NOMBRE[estado])}</title>}
      {estado === 'alerta' && <>
        <path d={contorno} />
        <circle cx="24" cy="20" r="8" fill="currentColor" />
        <circle cx="24" cy="20" r="2.5" fill="var(--fondo)" stroke="none" />
        <path d="M24 5V-1M12 8L9 3M36 8L39 3" />
      </>}
      {estado === 'desactualizado' && <>
        <path d={contorno} />
        <path d="M2 20H46" />
        <path d="M16 20a8 8 0 0 0 16 0z" fill="currentColor" />
      </>}
      {estado === 'sin_fallas_conocidas' && <>
        <path d={contorno} />
        <circle cx="24" cy="20" r="5.5" />
      </>}
      {estado === 'no_lo_se' && <path d="M4 17Q24 33 44 17M13 24l-3 6M24 26v7M35 24l3 6" />}
    </svg>
  )
  return conTexto
    ? <span className="estado">{dibujo}<span>{t(NOMBRE[estado])}</span></span>
    : dibujo
}

export function Logo({ tamano = 24 }: { tamano?: number }) {
  const cuadros = ['2,0', '1,1', '3,1', '0,2', '4,2', '0,3', '1,3', '2,3', '3,3', '4,3', '0,4', '4,4']
  return (
    <svg width={tamano} height={tamano} viewBox="0 0 49 49" aria-hidden="true">
      {cuadros.map((c) => {
        const [x, y] = c.split(',').map(Number)
        return <rect key={c} x={x * 10} y={y * 10} width="9" height="9" rx="1.5"
          fill={c === '2,0' ? 'var(--acento)' : 'var(--texto)'} />
      })}
    </svg>
  )
}

export function Barra({ por, total }: { por: PorEstado; total: number }) {
  const texto = resumir(por)
  return (
    <div className="barra" role="img" aria-label={texto} title={texto}>
      {ESTADOS.filter((e) => por[e] > 0).map((e) =>
        <span key={e} className={`fondo-${e}`} style={{ flexGrow: por[e] / (total || 1) }} />)}
    </div>
  )
}

export function Leyenda() {
  return <div className="leyenda">{ESTADOS.map((e) => <Ojo key={e} estado={e} ancho={28} conTexto />)}</div>
}

const HORAS_VIGENCIA = 72
export function AvisoFuentes({ fuentes }: { fuentes: Fuente[] }) {
  const viejas = fuentes.filter((f) => !f.ultimo_exito ||
    Date.now() - Date.parse(f.ultimo_exito) > HORAS_VIGENCIA * 3600e3)
  if (fuentes.length && !viejas.length) return null
  return (
    <p className="aviso">
      {viejas.length ? `${t('Sin actualizar: {fuentes}.', { fuentes: viejas.map((f) => f.nombre).join(', ') })} ` : `${t('Todavía no hay datos de ninguna fuente.')} `}
      {t('Las respuestas pueden estar incompletas.')} <a href="#/fuentes">{t('Ver fuentes')}</a>
    </p>
  )
}

export function Carga<T>({ de, children }:
  { de: { datos?: T; error?: string; actualizando?: boolean }; children: (datos: T) => ReactNode }) {
  // Funde solo si hubo que esperar; lo que ya estaba lo funde el cambio de pantalla.
  const [espero] = useState(() => !de.datos && !de.error)
  if (de.error) return <p className="aviso" role="alert">{de.error} {t('No sé cómo están tus equipos.')}</p>
  if (!de.datos) return <p className="suave mirando" role="status">{t('Mirando…')}</p>
  const contenido = children(de.datos)
  return <>
    {de.actualizando && <p className="actualizando" role="status">{t('Actualizando…')}</p>}
    {espero ? <div className="entra">{contenido}</div> : contenido}
  </>
}

export const fecha = (iso: string | null) =>
  iso ? iso.slice(0, 10).split('-').reverse().join('/') : t('sin dato')
export const equipos = (n: number) => n === 1 ? t('1 equipo') : t('{n} equipos', { n })

/** Campo de clave con botón para verla mientras se escribe. El ojo muestra el estado: tachado, no se ve. */
export function Clave({ etiqueta, valor, alEscribir, nueva = false }: {
  etiqueta: string; valor: string; alEscribir: (v: string) => void; nueva?: boolean
}) {
  const [visible, mostrar] = useState(false)
  const id = useId()
  const accion = visible ? t('Ocultar la clave') : t('Mostrar la clave')
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      <span className="con-ojo">
        <input id={id} type={visible ? 'text' : 'password'} autoComplete={nueva ? 'new-password' : 'current-password'} required minLength={nueva ? 12 : undefined} maxLength={128} value={valor} onChange={(e) => alEscribir(e.target.value)} />
        <button type="button" className="ver-clave" aria-label={accion} title={accion} onClick={() => mostrar(!visible)}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" aria-hidden="true">
            <path d="M2 12Q12 1.5 22 12Q12 22.5 2 12Z" strokeLinejoin="round" />
            <circle cx="12" cy="12" r="3" />
            <path className={visible ? 'tachado abierto' : 'tachado'} pathLength={1} d="M4 20L20 4" />
          </svg>
        </button>
      </span>
    </div>
  )
}

export function CampoCodigo({ valor, alEscribir }: { valor: string; alEscribir: (v: string) => void }) {
  return (
    <label>{t('Código que te llegó por correo')}
      <input inputMode="numeric" autoComplete="one-time-code" required autoFocus pattern="[0-9]{6}" maxLength={6} value={valor} onChange={(e) => alEscribir(e.target.value)} />
    </label>
  )
}
