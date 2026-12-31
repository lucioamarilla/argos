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

const actualizable = (q: FichaEquipo) => q.sistema.con_correccion > 0

function delSistema(q: FichaEquipo): [string, string] {
  const s = q.sistema
  const sin = s.fallas_total - s.con_correccion - s.con_pro
  const partes = [`${s.titulo} tiene ${plural(s.fallas_total)} conocidas`
    + (s.kev_total ? `, ${s.kev_total} ya usadas en ataques.` : '.')]
  if (s.reiniciar) partes.push('Hay un kernel corregido instalado: falta reiniciar.')
  if (s.con_pro) partes.push(`${plural(s.con_pro)} con corrección solo en Ubuntu Pro.`)
  if (sin) partes.push(`${plural(sin)} todavía sin corrección publicada.`)
  return [s.reiniciar ? 'Reiniciá la PC.' : actualizable(q) ? `Actualizá ${s.titulo}.`
    : 'No hay una actualización común para instalar.', partes.join(' ')]
}

function queHacer(q: FichaEquipo): [string, string] {
  const [primero] = q.programas   // vienen ordenados del peor al mejor
  // El sistema va primero si su estado es peor que el del programa más urgente.
  const orden = ['alerta', 'desactualizado']
  const lugar = (e?: string) => { const i = orden.indexOf(e ?? ''); return i < 0 ? orden.length : i }
  if (q.estado === 'alerta' || q.estado === 'desactualizado') {
    if (!primero || lugar(q.sistema.estado) < lugar(primero.estado)) return delSistema(q)
    return [q.estado === 'alerta' ? `Actualizá ${nombre(primero)} hoy.` : `Actualizá ${nombre(primero)}.`,
      explicacion(primero)]
  }
  if (q.estado === 'no_lo_se') {
    const dudas = q.programas.filter((p) => p.estado === 'no_lo_se')
      .map((p) => `${nombre(p)} (${p.motivos[0] ?? 'sin datos'})`)
    if (q.sistema.estado === 'no_lo_se') dudas.unshift(`${q.sistema.titulo} (${q.sistema.motivos[0] ?? 'sin datos'})`)
    dudas.push(...q.avisos)
    return ['No sé si está al día.', dudas.length ? `Revisá a mano: ${dudas.slice(0, 8).join('; ')}${dudas.length > 8 ? ` y ${dudas.length - 8} más` : ''}.`
      : 'No trae ningún programa.']
  }
  return ['Sin fallas conocidas.', 'No hace falta actualizar lo evaluado.']
}

function Parches({ q, empresa }: { q: FichaEquipo; empresa: string }) {
  const s = q.sistema
  return (
    <details>
      <summary className="programa">
        <span><strong>Parches de {s.titulo}</strong></span>
        <span><small>Con corrección</small><span className="mono">{s.con_correccion || '—'}</span></span>
        <span><small>En ataques</small><span className="mono">{s.kev_total || '—'}</span></span>
        <span><small>Fallas</small><span className="mono">{s.fallas_total || '—'}</span></span>
        <Ojo estado={s.estado} conTexto />
      </summary>
      <div className="por-que">
        {s.reiniciar && <p className="aviso">Falta reiniciar: hay un kernel corregido instalado que no está en uso.</p>}
        {s.motivos.map((m) => <p key={m} className="aviso">{m}</p>)}
        {s.estado === 'sin_fallas_conocidas' && <p className="suave">No hay correcciones publicadas sin instalar.</p>}
        {!!s.fallas?.length && <div className="desliza"><table>
          <thead><tr><th>Falla</th><th>Paquete</th><th>Instalada</th><th>Corrige</th></tr></thead>
          <tbody>{s.fallas.map((f) => (
            <tr key={f.cve}>
              <td className="mono"><a href={`#/e/${empresa}/cve/${f.cve}`}>{f.cve}</a>{f.en_kev && <span className="kev"> en ataques</span>}</td>
              <td className="mono">{f.paquete ?? 'Windows'}</td>
              <td className="mono">{f.instalada}</td>
              <td className="mono">{f.corrige ?? 'sin corrección'}{f.requiere_pro && ' (Ubuntu Pro)'}</td>
            </tr>
          ))}</tbody>
        </table></div>}
        {s.fallas_total > (s.fallas?.length ?? 0) && <p className="suave">Se muestran {s.fallas?.length} de {s.fallas_total}: primero las usadas en ataques y las que se pueden corregir.</p>}
      </div>
    </details>
  )
}

function Detalle({ p, empresa }: { p: Programa; empresa: string }) {
  return (
    <details>
      <summary className="programa">
        <span><strong>{nombre(p)}</strong></span>
        <span><small>Instalada</small><span className="mono">{p.version ?? 'sin dato'}</span></span>
        <span><small>Actualizar a</small><span className="mono">{p.actualizar_a ?? '—'}{p.actualizar_a?.includes('esm') && ' (Ubuntu Pro)'}</span></span>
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
      const vieja = !!q.fecha_inventario && Date.now() - Date.parse(q.fecha_inventario) > 30 * 864e5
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
              <dt>Visto por última vez</dt><dd className="mono">{fecha(q.visto)}</dd>
            </dl>
            {vieja && <p className="aviso">El inventario tiene más de 30 días: la PC puede haber cambiado.</p>}
            {(despues.length > 0 || q.sistema.soporte === 'sin_soporte') && <>
              <h3>Después</h3>
              {despues.map((p) => <p key={p.programa_id}>Actualizar {nombre(p)}.</p>)}
              {q.sistema.soporte === 'sin_soporte' && <p>Planificar el cambio de sistema operativo.</p>}
            </>}
          </aside>
          <section>
            <ul className="lineas"><li><Parches q={q} empresa={empresa} /></li>{q.programas.map((p) =>
              <li key={p.programa_id}><Detalle p={p} empresa={empresa} /></li>)}</ul>
          </section>
        </div>
      </>
    }}</Carga>
  )
}
