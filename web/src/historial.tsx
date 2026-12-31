import { usar, type Estado, type Evento, type HistorialDatos } from './api'
import { AvisoFuentes, Carga, Ojo, equipos, fecha } from './comunes'
import { locale, t } from './idioma'

const fallas = (n: number) => (n === 1 ? t('1 falla') : t('{n} fallas', { n }))
const donde = (lista: string[]) => lista.length === 1 ? lista[0] : equipos(lista.length)

function contar(e: Evento): [Estado, string] {
  const q = donde(e.equipos)
  const ataques = e.en_ataques ? ` (${t('en ataques: {n}', { n: e.en_ataques })})` : ''
  switch (e.tipo) {
    case 'inicio': return ['no_lo_se', t('Primera carga: {equipos}. Desde acá se anota lo que cambia.', { equipos: equipos(e.equipos.length) })]
    case 'corregido': return ['sin_fallas_conocidas', t('{nombre} actualizado en {q}. Fallas menos: {fallas}', { nombre: e.nombre, q, fallas: e.fallas }) + `${ataques}.`]
    case 'nueva': return [e.en_ataques ? 'alerta' : 'desactualizado', t('Fallas nuevas publicadas de {nombre} afectan a {q}: {fallas}', { nombre: e.nombre, q, fallas: fallas(e.fallas) }) + `${ataques}.`]
    case 'cambio': return [e.en_ataques ? 'alerta' : 'desactualizado', t('{nombre}: al cambiar lo instalado, {q} quedó con fallas de más: {fallas}', { nombre: e.nombre, q, fallas: e.fallas }) + `${ataques}.`]
    case 'sin_evaluar': return ['no_lo_se', t('{nombre} en {q}: ya no puedo confirmar {fallas}. No las cuento como corregidas.', { nombre: e.nombre, q, fallas: fallas(e.fallas) })]
    case 'retirada': return ['no_lo_se', t('Las fuentes dejaron de listar {fallas} de {nombre} en {q}. No cambió nada en el equipo.', { fallas: fallas(e.fallas), nombre: e.nombre, q })]
    case 'quitado': return ['no_lo_se', t('{nombre} ya no figura instalado en {q}.', { nombre: e.nombre, q })]
    case 'equipo_nuevo': return ['no_lo_se', t('Se sumó {q}.', { q })]
    default: return [e.en_ataques ? 'alerta' : 'desactualizado', t('Sigue pendiente: {nombre} en {q}, {fallas}', { nombre: e.nombre, q, fallas: fallas(e.fallas) }) + `${ataques}.`]
  }
}

const cuando = (iso: string) =>
  new Date(iso).toLocaleString(locale(), { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

function Semanas({ datos }: { datos: HistorialDatos['semanas'] }) {
  const tope = Math.max(1, ...datos.map((s) => s.en_ataques))
  return (
    <figure className="semanas">
      <figcaption className="suave">{t('Equipos con fallas usadas en ataques, últimas 6 semanas')}</figcaption>
      <ol>
        {datos.map((s, i) => (
          <li key={s.dia} title={`${fecha(s.dia)}: ${t('{n} de {equipos}', { n: s.en_ataques, equipos: equipos(s.equipos) })}`}>
            <span className="mono">{s.en_ataques}</span>
            <span className={i === datos.length - 1 ? 'columna ultima' : 'columna'} style={{ height: `${s.en_ataques / tope * 180}px` }} />
            <small className="mono suave">{fecha(s.dia).slice(0, 5)}</small>
          </li>
        ))}
      </ol>
      {datos.length === 1 && <p className="suave">{t('Todavía hay una sola semana con datos.')}</p>}
    </figure>
  )
}

export function Historial({ puedeCargar }: { puedeCargar: boolean }) {
  const historial = usar<HistorialDatos>(`/historial`)
  return (
    <>
      <h1>{t('Qué cambió')}</h1>
      <Carga de={historial}>{(h) => <>
        <AvisoFuentes fuentes={h.cobertura} />
        {!h.eventos.length ? <p className="suave">{t('Todavía no hay equipos cargados.')}{puedeCargar && <> <a href={`#/cargar`}>{t('Cargar equipos')}</a></>}</p> : (
          <div className="columnas invertidas">
            <aside><Semanas datos={h.semanas} /></aside>
            <ul className="lineas">
              {h.eventos.map((e, i) => {
                const [estado, texto] = contar(e)
                return (
                  <li key={i}>
                    <details>
                      <summary className="suceso">
                        <Ojo estado={estado} ancho={36} />
                        <span><small className="mono suave">{cuando(e.momento)}</small>{texto}</span>
                      </summary>
                      <p className="chips">{e.equipos.map((q) => <span key={q}>{q}</span>)}</p>
                    </details>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
      </>}</Carga>
    </>
  )
}
