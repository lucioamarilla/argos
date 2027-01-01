import { useState } from 'react'
import { pedir, usar, type Fuente } from './api'
import { Carga, fecha } from './comunes'
import { locale, t, type Clave } from './idioma'

const PARA_QUE: Record<string, Clave> = {
  cvelist: 'Lista general de fallas', kev: 'Fallas usadas en ataques', epss: 'Probabilidad de que se explote',
  nvd: 'Versiones que faltan en CVE List', msrc: 'Windows y Edge', mozilla: 'Firefox y Thunderbird',
  ubuntu: 'Paquetes de Ubuntu', debian: 'Paquetes de Debian', redhat: 'Paquetes de Red Hat',
  office: 'Microsoft 365 y Office', dotnet: 'Qué versión de .NET corrige cada falla', zoom: 'Zoom',
  comprobados: 'Correcciones que faltan en las demás fuentes',
}
const hora = (iso: string | null) => iso ? new Date(iso).toLocaleString(locale(), { hourCycle: 'h23' }) : t('nunca')

export function Fuentes({ puedeActualizar }: { puedeActualizar: boolean }) {
  const [vuelta, recargar] = useState(0)
  const [aviso, avisar] = useState('')
  const fuentes = usar<Fuente[]>(`/fuentes?v=${vuelta}`)

  async function actualizar() {
    try {
      await pedir(`/fuentes/actualizar`, { method: 'POST' })
      avisar(t('Pedido hecho. Bajar todo puede tardar varios minutos; recargá la página para ver cómo va.'))
      setTimeout(() => recargar((v) => v + 1), 20000)
    } catch (problema) {
      avisar((problema as Error).message)
    }
  }

  return (
    <>
      <h1>{t('¿Están al día los datos?')}</h1>
      <Carga de={fuentes}>{(lista) => <>
        {(!lista.length || lista.some((f) => !f.al_dia || f.ultimo_error)) &&
          <p className="aviso">{t('Hay fuentes atrasadas, con errores o sin datos. Algunas respuestas pueden quedar en “no lo sé” o incompletas.')}</p>}
        <div className="desliza"><table>
          <thead><tr><th>{t('Fuente')}</th><th>{t('Para qué sirve')}</th><th>{t('Última actualización')}</th><th>{t('Cubre fallas desde')}</th><th>{t('Estado')}</th></tr></thead>
          <tbody>{lista.map((f) => (
            <tr key={f.fuente_id}>
              <td><strong>{f.nombre}</strong></td>
              <td className="suave">{PARA_QUE[f.fuente_id] ? t(PARA_QUE[f.fuente_id]) : ''}</td>
              <td className="mono">{hora(f.ultimo_exito)}</td>
              <td className="mono">{f.cobertura_desde ? fecha(f.cobertura_desde) : '—'}</td>
              <td className={f.al_dia && !f.ultimo_error ? 'bien-texto' : 'atraso-texto'}>
                {f.al_dia ? t('Al día') : t('Atrasada')}
                {f.ultimo_error && <details><summary>{t('Falló el último intento')} ({hora(f.error_en)})</summary><span className="mono corta">{f.ultimo_error}</span></details>}
              </td>
            </tr>
          ))}</tbody>
        </table></div>
        {puedeActualizar && <p><button className="boton" onClick={actualizar}>{t('Actualizar ahora')}</button></p>}
        {aviso && <p className="suave" role="status">{aviso}</p>}
        <p className="suave">{t('La sincronización corre sola cada 12 horas. Una fuente sin éxito en 72 horas deja en “no lo sé” lo que dependa de ella.')}</p>
      </>}</Carga>
    </>
  )
}
