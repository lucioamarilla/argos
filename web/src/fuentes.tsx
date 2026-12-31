import { usar, type Fuente } from './api'
import { Carga, fecha } from './comunes'

export function Fuentes() {
  const fuentes = usar<Fuente[]>('/fuentes')
  return (
    <>
      <h1>¿Están al día los datos?</h1>
      <Carga de={fuentes}>{(lista) => <>
        {(!lista.length || lista.some((f) => !f.al_dia)) &&
          <p className="aviso">Hay fuentes atrasadas o sin datos. Algunas respuestas pueden quedar en “no lo sé”.</p>}
        <div className="desliza"><table>
          <thead><tr><th>Fuente</th><th>Última actualización</th><th>Cubre fallas desde</th><th>Estado</th></tr></thead>
          <tbody>{lista.map((f) => (
            <tr key={f.fuente_id}>
              <td>{f.nombre}</td>
              <td className="mono">{f.ultimo_exito ? new Date(f.ultimo_exito).toLocaleString('es-AR', { hourCycle: 'h23' }) : 'nunca'}</td>
              <td className="mono">{f.cobertura_desde ? fecha(f.cobertura_desde) : '—'}</td>
              <td className={f.al_dia ? 'bien-texto' : 'atraso-texto'}>{f.al_dia ? 'Al día' : 'Atrasada'}</td>
            </tr>
          ))}</tbody>
        </table></div>
        <p className="suave">La sincronización corre sola cada 12 horas.</p>
      </>}</Carga>
    </>
  )
}
