import { usar, type FichaEquipo, type Programa } from './api'
import { AvisoFuentes, Carga, Ojo, fecha, sistema } from './comunes'

const FUENTE: Record<string, string> = {
  cvelist: 'CVE List', nvd: 'NVD', msrc: 'Microsoft', mozilla: 'Mozilla', debian: 'Debian', ubuntu: 'Ubuntu',
}
const nombre = (p: Programa) => p.producto_nombre ?? p.nombre
const plural = (n: number) => (n === 1 ? '1 falla' : `${n} fallas`)

function explicacion(p: Programa) {
  const partes = [`La versión ${p.version} de ${nombre(p)} tiene ${plural(p.fallas_total)} conocidas`
    + (p.kev_total ? `, ${p.kev_total} ya usadas en ataques.` : '.')]
  if (p.actualizar_a) partes.push(`Actualizá a ${p.actualizar_a} o posterior.`)
  if (p.sin_correccion) partes.push(`${plural(p.sin_correccion)} sin versión corregida publicada.`)
  return partes.join(' ')
}

function queHacer(q: FichaEquipo): [string, string] {
  const [primero] = q.programas   // vienen ordenados del peor al mejor
  if (q.estado === 'alerta') return [`Actualizá ${nombre(primero)} hoy.`, explicacion(primero)]
  if (q.estado === 'desactualizado') return [`Actualizá ${nombre(primero)}.`, explicacion(primero)]
  if (q.estado === 'no_lo_se') {
    const dudosos = q.programas.filter((p) => p.estado === 'no_lo_se')
    return ['No sé si está al día.', dudosos.length
      ? `Revisá a mano: ${dudosos.map((p) => `${nombre(p)} (${p.motivos[0] ?? 'sin datos'})`).join('; ')}.`
      : 'No trae ningún programa.']
  }
  return ['Sin fallas conocidas.', 'No hace falta actualizar los programas evaluados.']
}

function Detalle({ p, empresa }: { p: Programa; empresa: string }) {
  return (
    <details>
      <summary className="programa">
        <span><strong>{nombre(p)}</strong></span>
        <span><small>Instalada</small><span className="mono">{p.version ?? 'sin dato'}</span></span>
        <span><small>Actualizar a</small><span className="mono">{p.actualizar_a ?? '—'}</span></span>
        <span><small>Fallas</small><span className="mono">{p.fallas_total || '—'}</span></span>
        <Ojo estado={p.estado} conTexto />
      </summary>
      <div className="por-que">
        {p.motivos.map((m) => <p key={m} className="aviso">{m}</p>)}
        {p.estado === 'sin_fallas_conocidas' && <p className="suave">Se comparó la versión con los avisos cargados y no coincide ninguno.</p>}
        {p.fallas.length > 0 && <div className="desliza">
          <table>
            <thead><tr><th>Falla</th><th>Corrige</th><th>Fuente</th><th>Publicada</th><th>Probabilidad (EPSS)</th></tr></thead>
            <tbody>{p.fallas.map((f) => (
              <tr key={f.cve}>
                <td className="mono"><a href={`#/e/${empresa}/cve/${f.cve}`}>{f.cve}</a>{f.en_kev && <span className="kev"> en ataques</span>}</td>
                <td className="mono">{f.corrige ?? 'no lo sé'}</td>
                <td>{FUENTE[f.fuente] ?? f.fuente}</td>
                <td className="mono">{f.publicada ? fecha(f.publicada) : 'sin dato'}</td>
                <td className="mono">{f.epss == null ? 'sin dato' : `${(f.epss * 100).toFixed(1)} %`}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>}
        {p.fallas_total > p.fallas.length && <p className="suave">Se muestran {p.fallas.length} de {p.fallas_total}: primero las usadas en ataques y las más probables.</p>}
      </div>
    </details>
  )
}

export function Pc({ empresa, equipo }: { empresa: string; equipo: string }) {
  const ficha = usar<FichaEquipo>(`/empresas/${empresa}/equipos/${equipo}`)
  return (
    <Carga de={ficha}>{(q) => {
      const [titulo, detalle] = queHacer(q)
      const despues = q.programas.slice(1).filter((p) => p.fallas_total > 0)
      return <>
        <p className="migas"><a href={`#/e/${empresa}/grupos`}>grupos</a> / <a href={`#/e/${empresa}/grupos/${q.grupo_id}`}>{q.grupo}</a> / {q.nombre}</p>
        <div className="encabezado-pc">
          <Ojo estado={q.estado} ancho={110} />
          <div><h1 className="titular">{titulo}</h1><p>{detalle}</p></div>
        </div>
        <AvisoFuentes fuentes={q.cobertura} />
        <div className="columnas invertidas">
          <aside>
            <h2 className="mono">{q.nombre}</h2>
            <dl>
              <dt>Sistema</dt><dd>{sistema(q.sistema.nombre)} <span className="mono">{q.sistema.version}</span></dd>
              <dt>Soporte</dt><dd className={q.sistema.soporte === 'sin_soporte' ? 'alerta-texto' : ''}>{q.sistema.explicacion}</dd>
              <dt>Inventario</dt><dd className="mono">{fecha(q.fecha_inventario)}</dd>
            </dl>
            <p className="suave">{q.sistema.aviso}.</p>
            {(despues.length > 0 || q.sistema.soporte === 'sin_soporte') && <>
              <h3>Después</h3>
              {despues.map((p) => <p key={p.programa_id}>Actualizar {nombre(p)}.</p>)}
              {q.sistema.soporte === 'sin_soporte' && <p>Planificar el cambio de sistema operativo.</p>}
            </>}
          </aside>
          <section>
            <ul className="lineas">{q.programas.map((p) =>
              <li key={p.programa_id}><Detalle p={p} empresa={empresa} /></li>)}</ul>
          </section>
        </div>
      </>
    }}</Carga>
  )
}
