import { usar, type ResumenEmpresa } from './api'
import { AvisoFuentes, Barra, Carga, Ojo, equipos } from './comunes'

function titular(r: ResumenEmpresa) {
  const { alerta, desactualizado, no_lo_se } = r.por_estado
  if (alerta) return `${equipos(alerta)} ${alerta === 1 ? 'tiene' : 'tienen'} fallas que ya se usan en ataques.`
  if (desactualizado) return `${equipos(desactualizado)} con programas desactualizados.`
  if (no_lo_se) return `No sé cómo ${no_lo_se === 1 ? 'está 1 equipo' : `están ${no_lo_se} equipos`}.`
  return 'Sin fallas conocidas en los programas evaluados.'
}

export function Inicio({ empresa }: { empresa: string }) {
  const resumen = usar<ResumenEmpresa>(`/empresas/${empresa}/resumen`)
  return (
    <Carga de={resumen}>{(r) => r.equipos_total === 0 ? (
      <>
        <h1>Argos todavía no ve ningún equipo.</h1>
        <p className="suave">Subí un archivo con tus equipos para saber qué actualizar primero.</p>
        <p><a className="boton" href={`#/e/${empresa}/cargar`}>Cargar equipos</a></p>
      </>
    ) : (
      <div className="columnas">
        <section>
          <AvisoFuentes fuentes={r.cobertura} />
          <h1 className="titular">{titular(r)}</h1>
          {r.acciones.length > 0 && <h2 className="antetitulo">Empezá por acá</h2>}
          <ul className="lineas">
            {r.acciones.map((a) => (
              <li key={a.producto}>
                <details>
                  <summary className="accion">
                    <Ojo estado={a.estado} ancho={44} />
                    <span><strong>Actualizar {a.nombre}</strong><small>{a.grupos.join(', ')}</small></span>
                    <span className="numero">{a.equipos.length}<small>{a.equipos.length === 1 ? 'equipo' : 'equipos'}</small></span>
                  </summary>
                  <p className="chips">{a.equipos.map((q) =>
                    <a key={q.equipo_id} href={`#/e/${empresa}/pc/${q.equipo_id}`}>{q.nombre}</a>)}</p>
                </details>
              </li>
            ))}
          </ul>
        </section>
        <aside>
          <h2>Tus grupos</h2>
          <ul className="lineas">
            {r.grupos.map((g) => (
              <li key={g.grupo_id}>
                <a className="grupo-corto" href={`#/e/${empresa}/grupos/${g.grupo_id}`}>
                  <span>{g.nombre}</span><span className="mono suave">{equipos(g.equipos_total)}</span>
                </a>
                <Barra por={g.por_estado} total={g.equipos_total} />
                <small className="suave">{g.por_estado.alerta} en ataques · {g.por_estado.no_lo_se} no lo sé</small>
              </li>
            ))}
          </ul>
          {r.por_estado.no_lo_se > 0 && <>
            <Ojo estado="no_lo_se" ancho={56} />
            <h3>De {equipos(r.por_estado.no_lo_se)} no lo sé.</h3>
            <p className="suave">Les falta algún dato o tienen programas que Argos no puede evaluar. Entrá a cada uno para ver por qué.</p>
          </>}
          {r.sin_soporte > 0 && <p className="aviso">{equipos(r.sin_soporte)} con un sistema operativo sin soporte.</p>}
          <p className="suave">Los parches del sistema operativo no se evalúan en esta versión.</p>
        </aside>
      </div>
    )}</Carga>
  )
}
