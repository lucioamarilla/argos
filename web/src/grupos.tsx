import { useState } from 'react'
import { ESTADOS, usar, type ResumenEmpresa, type ResumenGrupo } from './api'
import { AvisoFuentes, Barra, Carga, Leyenda, Ojo, equipos, resumir } from './comunes'

export function Grupos({ empresa }: { empresa: string }) {
  const resumen = usar<ResumenEmpresa>(`/empresas/${empresa}/resumen`)
  const [busqueda, buscar] = useState('')
  return (
    <>
      <div className="cabecera">
        <h1>Grupos</h1>
        <input type="search" placeholder="Buscar por nombre…" aria-label="Buscar grupo por nombre"
          value={busqueda} onChange={(e) => buscar(e.target.value)} />
      </div>
      <Carga de={resumen}>{(r) => <>
        <AvisoFuentes fuentes={r.cobertura} />
        {r.grupos.length === 0 && <p className="suave">Todavía no hay grupos. Se crean al cargar equipos.</p>}
        <ul className="lineas">
          {r.grupos.filter((g) => g.nombre.toLowerCase().includes(busqueda.toLowerCase())).map((g) => (
            <li key={g.grupo_id}>
              <a className="fila-grupo" href={`#/e/${empresa}/grupos/${g.grupo_id}`}>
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
  ['reader', 'Acrobat'], ['otro', 'Otros'],
]

export function Grupo({ empresa, grupo }: { empresa: string; grupo: string }) {
  const resumen = usar<ResumenGrupo>(`/empresas/${empresa}/grupos/${grupo}`)
  const [vista, ver] = useState<'equipo' | 'programa'>('equipo')
  const pc = (id: string) => `#/e/${empresa}/pc/${id}`
  return (
    <>
      <p className="migas"><a href={`#/e/${empresa}/grupos`}>grupos</a> / {resumen.datos?.nombre}</p>
      <Carga de={resumen}>{(r) => <>
        <div className="cabecera">
          <h1>{r.nombre}</h1>
          <a className="boton" href={`#/e/${empresa}/reportes/${grupo}`}>Reporte del grupo</a>
        </div>
        <p className="suave">{resumir(r.por_estado)}
          {r.sin_soporte > 0 && ` · ${r.sin_soporte} con sistema sin soporte`}</p>
        <AvisoFuentes fuentes={r.cobertura} />
        <div className="pestanas">
          <button aria-pressed={vista === 'equipo'} onClick={() => ver('equipo')}>Por equipo</button>
          <button aria-pressed={vista === 'programa'} onClick={() => ver('programa')}>Por programa</button>
        </div>
        {vista === 'equipo' ? <>
          <ul className="grilla">
            {r.equipos.map((q) => (
              <li key={q.equipo_id}>
                <a className={`tarjeta borde-${q.estado}`} href={pc(q.equipo_id)}>
                  <Ojo estado={q.estado} ancho={60} />
                  <span className="mono">{q.nombre}</span>
                  {q.sistema.soporte === 'sin_soporte' && <small>sin soporte</small>}
                </a>
              </li>
            ))}
          </ul>
          <h2>Qué actualizar en este grupo</h2>
          {r.acciones.length === 0 && <p className="suave">No hay nada con fallas conocidas. Revisá los equipos que figuran como “no lo sé”.</p>}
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
              <thead><tr><th scope="col">Equipo</th>{COLUMNAS.map(([id, n]) => <th key={id} scope="col">{n}</th>)}</tr></thead>
              <tbody>
                {r.equipos.map((q) => (
                  <tr key={q.equipo_id}>
                    <th scope="row"><a href={pc(q.equipo_id)}>{q.nombre}</a></th>
                    {COLUMNAS.map(([id]) => {
                      const estado = q.programas[id]
                      // Sin programas no se sabe qué hay: no es lo mismo que "no instalado".
                      if (!Object.keys(q.programas).length) return <td key={id}><Ojo estado="no_lo_se" /></td>
                      return <td key={id} className={estado && `celda-${estado}`}>
                        {estado ? <Ojo estado={estado} /> : <span className="suave" title="No figura instalado">—</span>}
                      </td>
                    })}
                  </tr>
                ))}
              </tbody>
              <tfoot><tr><th scope="row">equipos con fallas conocidas</th>{COLUMNAS.map(([id]) =>
                <td key={id} className="mono">{r.acciones.find((a) => a.producto === id)?.equipos.length ?? (id === 'otro' ? '?' : 0)}</td>)}</tr></tfoot>
            </table>
          </div>
        )}
        <Leyenda />
      </>}</Carga>
    </>
  )
}
