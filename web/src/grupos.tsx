import { useState } from 'react'
import { ESTADOS, usar, type ResumenEmpresa, type ResumenGrupo } from './api'
import { AvisoFuentes, Barra, Carga, Leyenda, Ojo, equipos, resumir } from './comunes'
import { t } from './idioma'

export function Grupos() {
  const resumen = usar<ResumenEmpresa>(`/resumen`)
  const [busqueda, buscar] = useState('')
  return (
    <>
      <div className="cabecera">
        <h1>{t('Grupos')}</h1>
        <input type="search" placeholder={t('Buscar por nombre…')} aria-label={t('Buscar grupo por nombre')}
          value={busqueda} onChange={(e) => buscar(e.target.value)} />
      </div>
      <Carga de={resumen}>{(r) => <>
        <AvisoFuentes fuentes={r.cobertura} />
        {r.grupos.length === 0 && <p className="suave">{t('Todavía no hay grupos. Se crean al cargar equipos.')}</p>}
        <ul className="lineas">
          {r.grupos.filter((g) => g.nombre.toLowerCase().includes(busqueda.toLowerCase())).map((g) => (
            <li key={g.grupo_id}>
              <a className="fila-grupo" href={`#/grupos/${g.grupo_id}`}>
                <span><strong>{g.nombre}</strong><small className="mono">{equipos(g.equipos_total)}</small></span>
                <Barra por={g.por_estado} total={g.equipos_total} />
                <span className="cuentas">{ESTADOS.map((e) =>
                  <span key={e}><Ojo estado={e} ancho={28} />{g.por_estado[e]}</span>)}</span>
              </a>
            </li>
          ))}
        </ul>
        <Leyenda />
      </>}</Carga>
    </>
  )
}

const COLUMNAS: [string, string][] = [
  ['chrome', 'Chrome'], ['edge', 'Edge'], ['firefox', 'Firefox'], ['7zip', '7-Zip'],
  ['reader', 'Acrobat'], ['otro', ''],
]

export function Grupo({ grupo }: { grupo: string }) {
  const resumen = usar<ResumenGrupo>(`/grupos/${grupo}`)
  const [vista, ver] = useState<'equipo' | 'programa'>('equipo')
  // El fundido es solo al tocar una pestaña, no al abrir la pantalla.
  const [tocada, tocar] = useState(false)
  const elegir = (v: 'equipo' | 'programa') => { if (v !== vista) { ver(v); tocar(true) } }
  const pc = (id: string) => `#/pc/${id}`
  return (
    <>
      <p className="migas"><a href={`#/grupos`}>{t('grupos')}</a> / {resumen.datos?.nombre}</p>
      <Carga de={resumen}>{(r) => <>
        <div className="cabecera">
          <h1>{r.nombre}</h1>
          <a className="boton" href={`#/reportes/${grupo}`}>{t('Reporte del grupo')}</a>
        </div>
        <p className="suave">{resumir(r.por_estado)}
          {r.sin_soporte > 0 && ` · ${t('{n} con sistema sin soporte', { n: r.sin_soporte })}`}</p>
        <AvisoFuentes fuentes={r.cobertura} />
        <div className="pestanas">
          <button aria-pressed={vista === 'equipo'} onClick={() => elegir('equipo')}>{t('Por equipo')}</button>
          <button aria-pressed={vista === 'programa'} onClick={() => elegir('programa')}>{t('Por programa')}</button>
        </div>
        <div key={vista} className={tocada ? 'entra' : undefined}>
        {vista === 'equipo' ? <>
          <ul className="grilla">
            {r.equipos.map((q) => (
              <li key={q.equipo_id}>
                <a className={`tarjeta borde-${q.estado}`} href={pc(q.equipo_id)}>
                  <Ojo estado={q.estado} ancho={60} />
                  <span className="mono">{q.nombre}</span>
                  {q.sistema.soporte === 'sin_soporte' && <small>{t('sin soporte')}</small>}
                </a>
              </li>
            ))}
          </ul>
          <h2>{t('Qué actualizar en este grupo')}</h2>
          {r.acciones.length === 0 && <p className="suave">{t('No hay nada con fallas conocidas. Revisá los equipos que figuran como “no lo sé”.')}</p>}
          <ul className="lineas">
            {r.acciones.map((a) => (
              <li key={a.producto} className="fila-accion">
                <Ojo estado={a.estado} /><span>{a.nombre}</span>
                <span className="chips">{a.equipos.map((q) =>
                  <a key={q.equipo_id} href={pc(q.equipo_id)}>{q.nombre}</a>)}</span>
              </li>
            ))}
          </ul>
        </> : (
          <div className="desliza">
            <table className="matriz">
              <thead><tr><th scope="col">{t('Equipo')}</th>{COLUMNAS.map(([id, n]) => <th key={id} scope="col">{id === 'otro' ? t('Otros') : n}</th>)}</tr></thead>
              <tbody>
                {r.equipos.map((q) => (
                  <tr key={q.equipo_id}>
                    <th scope="row"><a href={pc(q.equipo_id)}>{q.nombre}</a></th>
                    {COLUMNAS.map(([id]) => {
                      const estado = q.programas[id]
                      // Sin programas no se sabe qué hay: no es lo mismo que "no instalado".
                      if (!Object.keys(q.programas).length) return <td key={id}><Ojo estado="no_lo_se" /></td>
                      return <td key={id} className={estado && `celda-${estado}`}>
                        {estado ? <Ojo estado={estado} /> : <span className="suave" title={t('No figura instalado')}>—</span>}
                      </td>
                    })}
                  </tr>
                ))}
              </tbody>
              <tfoot><tr><th scope="row">{t('equipos con fallas conocidas')}</th>{COLUMNAS.map(([id]) =>
                <td key={id} className="mono">{r.acciones.find((a) => a.producto === id)?.equipos.length ?? (id === 'otro' ? '?' : 0)}</td>)}</tr></tfoot>
            </table>
          </div>
        )}
        </div>
        <Leyenda />
      </>}</Carga>
    </>
  )
}
