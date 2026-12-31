import { usar, type ResumenEmpresa } from './api'
import { AvisoFuentes, Barra, Carga, Ojo, equipos } from './comunes'
import { PrimerUso } from './primero'
import { t } from './idioma'

function titular(r: ResumenEmpresa) {
  const { alerta, desactualizado, no_lo_se } = r.por_estado
  if (alerta) return t(alerta === 1 ? '{equipos} tiene fallas que ya se usan en ataques.' : '{equipos} tienen fallas que ya se usan en ataques.', { equipos: equipos(alerta) })
  if (desactualizado) return t('{equipos} con programas desactualizados.', { equipos: equipos(desactualizado) })
  if (no_lo_se) return no_lo_se === 1 ? t('No sé cómo está 1 equipo.') : t('No sé cómo están {n} equipos.', { n: no_lo_se })
  return t('Sin fallas conocidas en los programas evaluados.')
}

export function Inicio({ puedeCargar }: { puedeCargar: boolean }) {
  const resumen = usar<ResumenEmpresa>(`/resumen`)
  return (
    <Carga de={resumen}>{(r) => r.equipos_total === 0 ? (
      <PrimerUso puedeCargar={puedeCargar} />
    ) : (
      <div className="columnas">
        <section>
          <AvisoFuentes fuentes={r.cobertura} />
          <h1 className="titular">{titular(r)}</h1>
          {r.acciones.length > 0 && <h2 className="antetitulo">{t('Empezá por acá')}</h2>}
          <ul className="lineas">
            {r.acciones.map((a) => (
              <li key={a.producto}>
                <details>
                  <summary className="accion">
                    <Ojo estado={a.estado} ancho={44} />
                    <span><strong>{t('Actualizar {nombre}', { nombre: a.nombre })}</strong><small>{a.grupos.join(', ')}</small></span>
                    <span className="numero">{a.equipos.length}<small>{a.equipos.length === 1 ? t('equipo') : t('equipos')}</small></span>
                  </summary>
                  <p className="chips">{a.equipos.map((q) =>
                    <a key={q.equipo_id} href={`#/pc/${q.equipo_id}`}>{q.nombre}</a>)}</p>
                </details>
              </li>
            ))}
          </ul>
        </section>
        <aside>
          <h2>{t('Tus grupos')}</h2>
          <ul className="lineas">
            {r.grupos.map((g) => (
              <li key={g.grupo_id}>
                <a className="grupo-corto" href={`#/grupos/${g.grupo_id}`}>
                  <span>{g.nombre}</span><span className="mono suave">{equipos(g.equipos_total)}</span>
                </a>
                <Barra por={g.por_estado} total={g.equipos_total} />
                <small className="suave">{t('{a} en ataques · {n} no lo sé', { a: g.por_estado.alerta, n: g.por_estado.no_lo_se })}</small>
              </li>
            ))}
          </ul>
          {r.por_estado.no_lo_se > 0 && <>
            <Ojo estado="no_lo_se" ancho={56} />
            <h3>{t('De {equipos} no lo sé.', { equipos: equipos(r.por_estado.no_lo_se) })}</h3>
            <p className="suave">{t('Les falta algún dato o tienen programas que Argos no puede evaluar. Entrá a cada uno para ver por qué.')}</p>
          </>}
          {r.sin_noticias > 0 && <p className="aviso">{t('{equipos} sin inventario nuevo hace más de 30 días: no los doy por buenos.', { equipos: equipos(r.sin_noticias) })}</p>}
          {r.sin_soporte > 0 && <p className="aviso">{t('{equipos} con un sistema operativo sin soporte.', { equipos: equipos(r.sin_soporte) })}</p>}
        </aside>
      </div>
    )}</Carga>
  )
}
