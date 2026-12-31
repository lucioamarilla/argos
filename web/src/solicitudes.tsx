import { useState } from 'react'
import { pedir, usar, type Solicitud } from './api'
import { Carga } from './comunes'

export function Solicitudes() {
  const [vuelta, recargar] = useState(0)
  const [aviso, avisar] = useState('')
  const lista = usar<Solicitud[]>(`/solicitudes?v=${vuelta}`)

  async function resolver(s: Solicitud, accion: 'aprobar' | 'rechazar' | 'enlace', hecho: string) {
    avisar('')
    try {
      await pedir(`/solicitudes/${s.solicitud_id}/${accion}`, { method: 'POST' })
      avisar(hecho)
      recargar((v) => v + 1)
    } catch (problema) {
      avisar((problema as Error).message)
    }
  }

  return (
    <>
      <h1>Solicitudes de acceso</h1>
      {aviso && <p className="aviso" role="status">{aviso}</p>}
      <Carga de={lista}>{(solicitudes) => solicitudes.length === 0 ? <p className="suave">No hay solicitudes.</p> : (
        <div className="desliza"><table>
          <thead><tr><th>Nombre</th><th>Correo confirmado</th><th>Empresa</th><th>Pedida</th><th>Estado</th><th></th></tr></thead>
          <tbody>{solicitudes.map((s) => (
            <tr key={s.solicitud_id}>
              <td><strong>{s.nombre}</strong></td>
              <td className="mono">{s.correo}</td>
              <td>{s.empresa}{s.empresa_existe && <small className="aviso">Ya hay una empresa con ese nombre</small>}</td>
              <td className="mono">{new Date(s.creada).toLocaleString('es-AR', { hourCycle: 'h23' })}</td>
              <td>{s.estado}</td>
              <td>
                {s.estado === 'pendiente' && <>
                  <button className="enlace" disabled={s.empresa_existe} onClick={() => resolver(s, 'aprobar', `Aprobada: se le mandó el enlace a ${s.correo}.`)}>Aprobar</button>{' '}
                  <button className="enlace" onClick={() => resolver(s, 'rechazar', 'Rechazada. No se le manda ningún correo.')}>Rechazar</button>
                </>}
                {s.estado === 'aprobada' && <button className="enlace" onClick={() => resolver(s, 'enlace', `Enlace nuevo enviado a ${s.correo}.`)}>Reenviar enlace</button>}
              </td>
            </tr>
          ))}</tbody>
        </table></div>
      )}</Carga>
    </>
  )
}
