import { useState } from 'react'
import { pedir, usar, type Fuente } from './api'
import { Carga, fecha } from './comunes'

const PARA_QUE: Record<string, string> = {
  cvelist: 'Lista general de fallas', kev: 'Fallas usadas en ataques', epss: 'Probabilidad de que se explote',
  nvd: 'Versiones que faltan en CVE List', msrc: 'Windows y Edge', mozilla: 'Firefox y Thunderbird',
  ubuntu: 'Paquetes de Ubuntu', debian: 'Paquetes de Debian', redhat: 'Paquetes de Red Hat',
}
const hora = (iso: string | null) => iso ? new Date(iso).toLocaleString('es-AR', { hourCycle: 'h23' }) : 'nunca'

export function Fuentes({ puedeActualizar }: { puedeActualizar: boolean }) {
  const [vuelta, recargar] = useState(0)
  const [aviso, avisar] = useState('')
  const fuentes = usar<Fuente[]>(`/fuentes?v=${vuelta}`)

  async function actualizar() {
    try {
      await pedir(`/fuentes/actualizar`, { method: 'POST' })
      avisar('Pedido hecho. Bajar todo puede tardar varios minutos; recargá la página para ver cómo va.')
      setTimeout(() => recargar((v) => v + 1), 20000)
    } catch (problema) {
      avisar((problema as Error).message)
    }
  }

  return (
    <>
      <h1>¿Están al día los datos?</h1>
      <Carga de={fuentes}>{(lista) => <>
        {(!lista.length || lista.some((f) => !f.al_dia || f.ultimo_error)) &&
          <p className="aviso">Hay fuentes atrasadas, con errores o sin datos. Algunas respuestas pueden quedar en “no lo sé” o incompletas.</p>}
        <div className="desliza"><table>
          <thead><tr><th>Fuente</th><th>Para qué sirve</th><th>Última actualización</th><th>Cubre fallas desde</th><th>Estado</th></tr></thead>
          <tbody>{lista.map((f) => (
            <tr key={f.fuente_id}>
              <td><strong>{f.nombre}</strong></td>
              <td className="suave">{PARA_QUE[f.fuente_id] ?? ''}</td>
              <td className="mono">{hora(f.ultimo_exito)}</td>
              <td className="mono">{f.cobertura_desde ? fecha(f.cobertura_desde) : '—'}</td>
              <td className={f.al_dia && !f.ultimo_error ? 'bien-texto' : 'atraso-texto'}>
                {f.al_dia ? 'Al día' : 'Atrasada'}
                {f.ultimo_error && <details><summary>Falló el último intento ({hora(f.error_en)})</summary><span className="mono corta">{f.ultimo_error}</span></details>}
              </td>
            </tr>
          ))}</tbody>
        </table></div>
        {puedeActualizar && <p><button className="boton" onClick={actualizar}>Actualizar ahora</button></p>}
        {aviso && <p className="suave" role="status">{aviso}</p>}
        <p className="suave">La sincronización corre sola cada 12 horas. Una fuente sin éxito en 72 horas deja en “no lo sé” lo que dependa de ella.</p>
      </>}</Carga>
    </>
  )
}
