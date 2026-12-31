import { useState, type DragEvent } from 'react'
import { pedir, type Cargado, type Empresa, type Revision } from './api'
import { Ojo, equipos } from './comunes'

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

export function Cargar({ empresa }: { empresa: Empresa }) {
  const [archivos, elegir] = useState<Archivo[]>([])
  const [listo, fijarListo] = useState<Cargado>()
  const [error, fijarError] = useState('')
  const [ocupado, ocupar] = useState(false)
  const revision = archivos.length ? juntar(archivos) : undefined

  const enviar = <T,>(f: File, revisar: boolean) =>
    pedir<T>(`/empresas/${empresa.empresa_id}/carga?revisar=${revisar}`, {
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
      if (f.size > MAXIMO) { mal.push(`${f.name}: supera los 5 MB.`); continue }
      try { bien.push({ f, revision: await enviar<Revision>(f, true) }) }
      catch (e) { mal.push(`${f.name}: ${(e as Error).message}`) }
    }
    elegir(bien)
    fijarError(mal.join(' '))
    ocupar(false)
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
      fijarListo(total)
      elegir([])
    } catch (e) {
      fijarError((e as Error).message)
    } finally {
      ocupar(false)
    }
  }

  const soltar = (e: DragEvent) => { e.preventDefault(); revisarArchivos([...e.dataTransfer.files]) }

  return (
    <>
      <p className="migas">cargar / {empresa.nombre}</p>
      <h1>{revision ? 'Revisá antes de guardar.' : 'Sumá equipos para que Argos los mire.'}</h1>
      {error && <p className="aviso" role="alert">{error}</p>}
      {ocupado && <p className="suave" role="status">Leyendo el archivo…</p>}

      {listo && <>
        <p role="status">Guardado: {equipos(listo.equipos_creados)} nuevos y {listo.equipos_actualizados} actualizados
          {listo.equipos_rechazados.length > 0 && `. Sin cargar por errores: ${listo.equipos_rechazados.length}`}.</p>
        <p><a className="boton" href={`#/e/${empresa.empresa_id}/inicio`}>Ver qué actualizar</a></p>
      </>}

      {!revision && <>
        <label className="soltar" onDragOver={(e) => e.preventDefault()} onDrop={soltar}>
          <Ojo estado="no_lo_se" ancho={90} />
          <strong>Soltá acá tus archivos CSV o JSON</strong>
          <span className="suave">o elegilo desde tu computadora</span>
          <input type="file" multiple accept=".csv,.json,text/csv,application/json"
            onChange={(e) => { revisarArchivos([...(e.target.files ?? [])]); e.target.value = '' }} />
        </label>
        <h2>Que cada PC arme su archivo</h2>
        <p>El script solo lee, no instala nada y no usa la red. Podés abrirlo y leerlo antes de correrlo.</p>
        <div className="botones">
          <a className="boton secundario" href="/scripts/windows" download>Script para Windows</a>
          <a className="boton secundario" href="/scripts/linux" download>Script para Linux</a>
        </div>
        <p className="suave">Windows: <span className="mono">powershell -ExecutionPolicy Bypass -File .\argos-inventario.ps1 -Grupo "Administración"</span></p>
        <p className="suave">Linux: <span className="mono">sh argos-inventario.sh -g "Administración"</span></p>
        <p className="suave">Cada uno deja un archivo JSON. Subí todos juntos.</p>
        <h2>O armalo a mano</h2>
        <p className="suave">CSV para muchos equipos, una fila por programa, separado por punto y coma:</p>
        <p className="mono suave corta">{COLUMNAS}</p>
        <p className="suave">JSON para un equipo, con esos mismos datos y una lista <span className="mono">programas</span>.</p>
      </>}

      {revision && <>
        <p className="suave">{equipos(revision.equipos)} ({revision.equipos_nuevos} nuevos, {revision.equipos_actualizados} se actualizan)
          · {revision.programas_reconocidos} programas reconocidos · grupos: {revision.grupos.join(', ') || 'ninguno'}</p>
        {revision.errores.length > 0 && <>
          <h2>Filas con error</h2>
          <p className="aviso">Los equipos con algún error no se cargan: {revision.equipos_rechazados.length}.</p>
          <div className="desliza"><table>
            <thead><tr><th>Fila</th><th>Identificador</th><th>Problema</th></tr></thead>
            <tbody>{revision.errores.map((e, i) =>
              <tr key={i}><td className="mono">{e.fila}</td><td className="mono">{e.identificador}</td><td>{e.motivo}</td></tr>)}</tbody>
          </table></div>
        </>}
        {revision.avisos.length > 0 && <>
          <h2>Va a quedar como “no lo sé” ({revision.avisos_total})</h2>
          <div className="desliza"><table>
            <thead><tr><th>Equipo</th><th>Lo que decía el archivo</th><th>Problema</th></tr></thead>
            <tbody>{revision.avisos.map((a, i) =>
              <tr key={i}><td className="mono">{a.equipo}</td><td className="mono">{a.dicho}</td><td>{a.problema}</td></tr>)}</tbody>
          </table></div>
          {revision.avisos_total > revision.avisos.length && <p className="suave">Se muestran los primeros {revision.avisos.length}.</p>}
        </>}
        <p>Lo que Argos no reconoce queda como “no lo sé”. Nunca como “sin fallas”.</p>
        <p className="suave">Si un equipo ya estaba, su lista de programas se reemplaza por la del archivo.</p>
        <div className="botones">
          <button className="boton" disabled={ocupado || revision.equipos === 0} onClick={guardar}>Guardar</button>
          <button className="boton secundario" onClick={() => elegir([])}>Subir otros archivos</button>
        </div>
      </>}
    </>
  )
}
