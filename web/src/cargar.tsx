import { useState, type DragEvent } from 'react'
import { pedir, type Cargado, type Empresa, type Revision } from './api'
import { Ojo, equipos } from './comunes'

const MAXIMO = 5 * 1024 * 1024
const COLUMNAS = 'identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario'

export function Cargar({ empresa }: { empresa: Empresa }) {
  const [archivo, elegir] = useState<File>()
  const [revision, fijarRevision] = useState<Revision>()
  const [listo, fijarListo] = useState<Cargado>()
  const [error, fijarError] = useState('')
  const [ocupado, ocupar] = useState(false)

  async function enviar<T>(f: File, revisar: boolean): Promise<T | undefined> {
    fijarError('')
    ocupar(true)
    try {
      return await pedir<T>(`/empresas/${empresa.empresa_id}/carga?revisar=${revisar}`, {
        method: 'POST', body: f,
        headers: { 'Content-Type': f.name.toLowerCase().endsWith('.json') ? 'application/json' : 'text/csv' },
      })
    } catch (e) {
      fijarError((e as Error).message)
    } finally {
      ocupar(false)
    }
  }

  async function revisarArchivo(f?: File) {
    fijarRevision(undefined)
    fijarListo(undefined)
    if (!f) return
    if (f.size > MAXIMO) return fijarError('El archivo supera los 5 MB.')
    elegir(f)
    fijarRevision(await enviar<Revision>(f, true))
  }

  async function guardar() {
    const r = await enviar<Cargado>(archivo!, false)
    if (r) { fijarListo(r); fijarRevision(undefined) }
  }

  const soltar = (e: DragEvent) => { e.preventDefault(); revisarArchivo(e.dataTransfer.files[0]) }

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
          <strong>Soltá tu archivo CSV o JSON acá</strong>
          <span className="suave">o elegilo desde tu computadora</span>
          <input type="file" accept=".csv,.json,text/csv,application/json"
            onChange={(e) => { revisarArchivo(e.target.files?.[0]); e.target.value = '' }} />
        </label>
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
          <button className="boton secundario" onClick={() => fijarRevision(undefined)}>Subir otro archivo</button>
        </div>
      </>}
    </>
  )
}
