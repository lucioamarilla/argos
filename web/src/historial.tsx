import { usar, type Estado, type Evento, type HistorialDatos } from './api'
import { AvisoFuentes, Carga, Ojo, equipos, fecha } from './comunes'

const fallas = (n: number) => `${n} ${n === 1 ? 'falla' : 'fallas'}`
const donde = (lista: string[]) => lista.length === 1 ? lista[0] : equipos(lista.length)

function contar(e: Evento): [Estado, string] {
  const q = donde(e.equipos)
  const ataques = e.en_ataques ? ` (${e.en_ataques} ${e.en_ataques === 1 ? 'usada' : 'usadas'} en ataques)` : ''
  switch (e.tipo) {
    case 'inicio': return ['no_lo_se', `Primera carga: ${equipos(e.equipos.length)}. Desde acá se anota lo que cambia.`]
    case 'corregido': return ['sin_fallas_conocidas', `${e.nombre} actualizado en ${q}: ${fallas(e.fallas)} menos${ataques}.`]
    case 'nueva': return [e.en_ataques ? 'alerta' : 'desactualizado', `Fallas nuevas publicadas de ${e.nombre} afectan a ${q}: ${fallas(e.fallas)}${ataques}.`]
    case 'cambio': return [e.en_ataques ? 'alerta' : 'desactualizado', `${e.nombre}: al cambiar lo instalado, ${q} quedó con ${fallas(e.fallas)} más${ataques}.`]
    case 'sin_evaluar': return ['no_lo_se', `${e.nombre} en ${q}: ya no puedo confirmar ${fallas(e.fallas)}. No las cuento como corregidas.`]
    case 'retirada': return ['no_lo_se', `Las fuentes dejaron de listar ${fallas(e.fallas)} de ${e.nombre} en ${q}. No cambió nada en el equipo.`]
    case 'quitado': return ['no_lo_se', `${e.nombre} ya no figura instalado en ${q}.`]
    case 'equipo_nuevo': return ['no_lo_se', `Se sumó ${q}.`]
    default: return [e.en_ataques ? 'alerta' : 'desactualizado', `Sigue pendiente: ${e.nombre} en ${q}, ${fallas(e.fallas)}${ataques}.`]
  }
}

const cuando = (iso: string) =>
  new Date(iso).toLocaleString('es-AR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

function Semanas({ datos }: { datos: HistorialDatos['semanas'] }) {
  const tope = Math.max(1, ...datos.map((s) => s.en_ataques))
  return (
    <figure className="semanas">
      <figcaption className="suave">Equipos con fallas usadas en ataques, últimas 6 semanas</figcaption>
      <ol>
        {datos.map((s, i) => (
          <li key={s.dia} title={`${fecha(s.dia)}: ${s.en_ataques} de ${equipos(s.equipos)}`}>
            <span className="mono">{s.en_ataques}</span>
            <span className={i === datos.length - 1 ? 'columna ultima' : 'columna'} style={{ height: `${s.en_ataques / tope * 180}px` }} />
            <small className="mono suave">{fecha(s.dia).slice(0, 5)}</small>
          </li>
        ))}
      </ol>
      {datos.length === 1 && <p className="suave">Todavía hay una sola semana con datos.</p>}
    </figure>
  )
}

export function Historial({ puedeCargar }: { puedeCargar: boolean }) {
  const historial = usar<HistorialDatos>(`/historial`)
  return (
    <>
      <h1>Qué cambió</h1>
      <Carga de={historial}>{(h) => <>
        <AvisoFuentes fuentes={h.cobertura} />
        {!h.eventos.length ? <p className="suave">Todavía no hay equipos cargados.{puedeCargar && <> <a href={`#/cargar`}>Cargar equipos</a></>}</p> : (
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
