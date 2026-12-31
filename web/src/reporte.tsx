import { useState } from 'react'
import { pedir, usar, type Reporte, type ResumenEmpresa } from './api'
import { Carga } from './comunes'
import { locale, t, type Clave } from './idioma'

const TIPOS: [string, Clave, Clave][] = [
  ['direccion', 'Resumen para dirección', 'Para quien decide: qué hacer y qué podría pasar. Sin códigos.'],
  ['peligros', 'Peligros priorizados', 'Las fallas, de la más urgente a la menos.'],
  ['equipos', 'Detalle por equipo', 'Cada equipo con sus programas y qué actualizar.'],
]
const NOMBRE = Object.fromEntries(TIPOS.map(([id, n]) => [id, n]))

export function Reportes({ grupo }: { grupo?: string }) {
  const [vuelta, recargar] = useState(0)
  const resumen = usar<ResumenEmpresa>(`/resumen`)
  const lista = usar<Reporte[]>(`/reportes?v=${vuelta}`)
  const [alcance, elegir] = useState(grupo ?? '')
  const [haciendo, hacer] = useState('')
  const [nuevo, fijar] = useState<string>()
  const [error, fallar] = useState('')
  const url = (id: string) => `/reportes/${id}.pdf`

  async function generar(tipo: string) {
    hacer(tipo)
    fallar('')
    try {
      const r = await pedir<{ reporte_id: string }>(`/reportes`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tipo, grupo_id: alcance || null }),
      })
      fijar(r.reporte_id)
      recargar((v) => v + 1)
    } catch (e) {
      fallar((e as Error).message)
    } finally {
      hacer('')
    }
  }

  return (
    <>
      <h1>{t('Reportes')}</h1>
      <Carga de={resumen}>{(r) => (
        <p><label>{t('De qué')}: <select value={alcance} onChange={(e) => elegir(e.target.value)}>
          <option value="">{t('Toda la empresa')}</option>
          {r.grupos.map((g) => <option key={g.grupo_id} value={g.grupo_id}>{g.nombre}</option>)}
        </select></label></p>
      )}</Carga>
      <ul className="lineas">{TIPOS.map(([id, nombre, explica]) => (
        <li key={id} className="fila-reporte">
          <span><strong>{t(nombre)}</strong><small>{t(explica)}</small></span>
          <button className="boton" disabled={!!haciendo} onClick={() => generar(id)}>
            {haciendo === id ? t('Generando…') : t('Generar PDF')}</button>
        </li>
      ))}</ul>
      {error && <p className="aviso" role="alert">{error}</p>}
      {nuevo && <>
        <p role="status">{t('Listo.')} <a href={url(nuevo)}>{t('Descargar PDF')}</a></p>
        <iframe className="vista" title={t('Vista del reporte')} src={`${url(nuevo)}?ver=true`} />
      </>}
      <h2>{t('Guardados')}</h2>
      <Carga de={lista}>{(filas) => filas.length === 0
        ? <p className="suave">{t('Todavía no hay reportes.')}</p>
        : <div className="desliza"><table>
          <thead><tr><th>{t('Fecha')}</th><th>{t('Reporte')}</th><th>{t('De qué')}</th><th></th></tr></thead>
          <tbody>{filas.map((f) => (
            <tr key={f.reporte_id}>
              <td className="mono">{new Date(f.creado).toLocaleString(locale(), { hourCycle: 'h23' })}</td>
              <td>{NOMBRE[f.tipo] && t(NOMBRE[f.tipo])}</td><td>{f.alcance}</td>
              <td><a href={url(f.reporte_id)}>{t('Descargar')}</a></td>
            </tr>
          ))}</tbody>
        </table></div>}</Carga>
    </>
  )
}
