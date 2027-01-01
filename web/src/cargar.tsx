import { useState, type DragEvent } from 'react'
import { pedir, type Cargado, type Revision } from './api'
import { Ojo, equipos } from './comunes'
import { t } from './idioma'
import { transicion } from './transicion'

const MAXIMO = 5 * 1024 * 1024
const COLUMNAS = 'identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario'

type Archivo = { f: File; revision: Revision }

/** Junta las revisiones de varios archivos en una sola. */
function juntar(lista: Archivo[]): Revision {
  const r = lista.map((a) => a.revision)
  const suma = (k: 'equipos' | 'equipos_nuevos' | 'equipos_actualizados' | 'programas_reconocidos' | 'avisos_total') =>
    r.reduce((n, x) => n + x[k], 0)
  return {
    equipos: suma('equipos'), equipos_nuevos: suma('equipos_nuevos'),
    equipos_actualizados: suma('equipos_actualizados'), programas_reconocidos: suma('programas_reconocidos'),
    avisos_total: suma('avisos_total'), avisos: r.flatMap((x) => x.avisos).slice(0, 500),
    errores: r.flatMap((x) => x.errores).slice(0, 500),
    equipos_rechazados: r.flatMap((x) => x.equipos_rechazados),
    grupos: [...new Set(r.flatMap((x) => x.grupos))].sort(),
  }
}

export function Cargar({ empresa }: { empresa: string }) {
  const [archivos, elegir] = useState<Archivo[]>([])
  const [listo, fijarListo] = useState<Cargado>()
  const [error, fijarError] = useState('')
  const [ocupado, ocupar] = useState(false)
  const [encima, marcar] = useState(false)
  const revision = archivos.length ? juntar(archivos) : undefined

  const enviar = <T,>(f: File, revisar: boolean) =>
    pedir<T>(`/carga?revisar=${revisar}`, {
      method: 'POST', body: f,
      headers: { 'Content-Type': f.name.toLowerCase().endsWith('.json') ? 'application/json' : 'text/csv' },
    })

  async function revisarArchivos(lista: File[]) {
    elegir([])
    fijarListo(undefined)
    fijarError('')
    ocupar(true)
    const bien: Archivo[] = []
    const mal: string[] = []
    for (const f of lista) {
      if (f.size > MAXIMO) { mal.push(`${f.name}: ${t('supera los 5 MB.')}`); continue }
      try { bien.push({ f, revision: await enviar<Revision>(f, true) }) }
      catch (e) { mal.push(`${f.name}: ${(e as Error).message}`) }
    }
    transicion(() => {
      elegir(bien)
      fijarError(mal.join(' '))
      ocupar(false)
    })
  }

  async function guardar() {
    fijarError('')
    ocupar(true)
    const total: Cargado = { equipos_creados: 0, equipos_actualizados: 0, equipos_rechazados: [] }
    try {
      for (const { f } of archivos) {
        const r = await enviar<Cargado>(f, false)
        total.equipos_creados += r.equipos_creados
        total.equipos_actualizados += r.equipos_actualizados
        total.equipos_rechazados.push(...r.equipos_rechazados)
      }
      transicion(() => { fijarListo(total); elegir([]) })
    } catch (e) {
      fijarError((e as Error).message)
    } finally {
      ocupar(false)
    }
  }

  const soltar = (e: DragEvent) => { e.preventDefault(); marcar(false); revisarArchivos([...e.dataTransfer.files]) }
  const arrastrar = (e: DragEvent) => { e.preventDefault(); marcar(e.dataTransfer.types.includes('Files')) }
  // Pasar sobre un hijo de la zona también dispara dragleave.
  const salir = (e: DragEvent) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) marcar(false) }

  return (
    <>
      <p className="migas">{t('cargar')} / {empresa}</p>
      <h1>{revision ? t('Revisá antes de guardar.') : t('Sumá equipos para que Argos los mire.')}</h1>
      {error && <p className="aviso" role="alert">{error}</p>}
      {ocupado && <p className="suave" role="status">{t('Leyendo el archivo…')}</p>}

      {listo && <>
        <p role="status">{t('Guardado. Nuevos: {nuevos}. Actualizados: {actualizados}.', { nuevos: listo.equipos_creados, actualizados: listo.equipos_actualizados })}
          {listo.equipos_rechazados.length > 0 && ` ${t('Sin cargar por errores: {n}.', { n: listo.equipos_rechazados.length })}`}</p>
        <p><a className="boton" href={`#/inicio`}>{t('Ver qué actualizar')}</a></p>
      </>}

      {!revision && <>
        <label className={encima ? 'soltar encima' : 'soltar'} onDragEnter={arrastrar} onDragOver={arrastrar} onDragLeave={salir} onDrop={soltar}>
          <Ojo estado="no_lo_se" ancho={90} />
          <strong>{t('Soltá acá tus archivos CSV o JSON')}</strong>
          <span className="suave">{t('o elegilo desde tu computadora')}</span>
          <input className="oculto" type="file" multiple accept=".csv,.json,text/csv,application/json"
            onChange={(e) => { revisarArchivos([...(e.target.files ?? [])]); e.target.value = '' }} />
          <span className="boton secundario">{t('Elegir archivos')}</span>
        </label>
        <h2>{t('Que cada PC arme su archivo')}</h2>
        <p>{t('El script solo lee, no instala nada y no usa la red. Podés abrirlo y leerlo antes de correrlo.')}</p>
        <div className="botones">
          <a className="boton secundario" href="/scripts/windows" download>{t('Script para Windows')}</a>
          <a className="boton secundario" href="/scripts/linux" download>{t('Script para Linux')}</a>
        </div>
        <p className="suave">Windows: <span className="mono">powershell -ExecutionPolicy Bypass -File .\argos-inventario.ps1 -Grupo "{t('Administración')}"</span></p>
        <p className="suave">Linux: <span className="mono">sh argos-inventario.sh -g "{t('Administración')}"</span></p>
        <p className="suave">{t('Cada uno deja un archivo JSON. Subí todos juntos.')}</p>
        <h2>{t('O armalo a mano')}</h2>
        <p className="suave">{t('CSV para muchos equipos, una fila por programa, separado por punto y coma:')}</p>
        <p className="mono suave corta">{COLUMNAS}</p>
        <p className="suave">{t('JSON para un equipo, con esos mismos datos y una lista')} <span className="mono">programas</span>.</p>
      </>}

      {revision && <>
        <p className="suave">{equipos(revision.equipos)} ({t('{nuevos} nuevos, {actualizados} se actualizan', { nuevos: revision.equipos_nuevos, actualizados: revision.equipos_actualizados })})
          · {t('Programas reconocidos: {n}', { n: revision.programas_reconocidos })} · {t('grupos')}: {revision.grupos.join(', ') || t('ninguno')}</p>
        {revision.errores.length > 0 && <>
          <h2>{t('Filas con error')}</h2>
          <p className="aviso">{t('Los equipos con algún error no se cargan: {n}.', { n: revision.equipos_rechazados.length })}</p>
          <div className="desliza"><table>
            <thead><tr><th>{t('Fila')}</th><th>{t('Identificador')}</th><th>{t('Problema')}</th></tr></thead>
            <tbody>{revision.errores.map((e, i) =>
              <tr key={i}><td className="mono">{e.fila}</td><td className="mono">{e.identificador}</td><td>{e.motivo}</td></tr>)}</tbody>
          </table></div>
        </>}
        {revision.avisos.length > 0 && <>
          <h2>{t('Va a quedar como “no lo sé”')} ({revision.avisos_total})</h2>
          <div className="desliza"><table>
            <thead><tr><th>{t('Equipo')}</th><th>{t('Lo que decía el archivo')}</th><th>{t('Problema')}</th></tr></thead>
            <tbody>{revision.avisos.map((a, i) =>
              <tr key={i}><td className="mono">{a.equipo}</td><td className="mono">{a.dicho}</td><td>{a.problema}</td></tr>)}</tbody>
          </table></div>
          {revision.avisos_total > revision.avisos.length && <p className="suave">{t('Se muestran los primeros {n}.', { n: revision.avisos.length })}</p>}
        </>}
        <p>{t('Lo que Argos no reconoce queda como “no lo sé”. Nunca como “sin fallas”.')}</p>
        <p className="suave">{t('Si un equipo ya estaba, su lista de programas se reemplaza por la del archivo.')}</p>
        <div className="botones">
          <button className="boton" disabled={ocupado || revision.equipos === 0} onClick={guardar}>{t('Guardar')}</button>
          <button className="boton secundario" onClick={() => transicion(() => elegir([]))}>{t('Subir otros archivos')}</button>
        </div>
      </>}
    </>
  )
}
