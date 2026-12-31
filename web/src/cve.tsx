import { useEffect, useState, type FormEvent } from 'react'
import { pedir, type Afectado, type RespuestaCve } from './api'
import { Ojo, equipos, fecha } from './comunes'

const INTENTOS = 20   // cada 3 segundos

function Afectados({ quienes, empresa }: { quienes: Afectado[]; empresa: string }) {
  return (
    <div className="desliza"><table>
      <thead><tr><th>Equipo</th><th>Grupo</th><th>Programa</th><th>Instalada</th><th>Corrige</th></tr></thead>
      <tbody>{quienes.flatMap((q) => (q.programas.length ? q.programas : [null]).map((p, i) => (
        <tr key={`${q.equipo_id}-${i}`}>
          <td className="mono"><a href={`#/e/${empresa}/pc/${q.equipo_id}`}>{q.nombre}</a></td>
          <td>{q.grupo}</td>
          <td>{p ? p.nombre : 'sin programas'}</td>
          <td className="mono">{p ? p.version ?? 'sin versión' : '—'}</td>
          <td className="mono">{p?.corrige ?? 'no lo sé'}</td>
        </tr>
      )))}</tbody>
    </table></div>
  )
}

function Respuesta({ r, empresa, agotado }: { r: RespuestaCve; empresa: string; agotado: boolean }) {
  const { impacto, ficha } = r
  const titulo = impacto.afecta === 'si' ? `Sí, afecta a ${equipos(impacto.afectados.length)}.`
    : impacto.afecta === 'no' ? 'No afecta a los programas cargados.' : 'No lo sé si los afecta.'
  const ojo = impacto.afecta === 'si' ? (r.en_kev ? 'alerta' : 'desactualizado')
    : impacto.afecta === 'no' ? 'sin_fallas_conocidas' : 'no_lo_se'
  const buscando = r.estado === 'buscando' || r.falta_detalle
  return (
    <section aria-live="polite">
      <div className="encabezado-pc">
        <Ojo estado={ojo} ancho={96} />
        <div><h2 className="titular">{titulo}</h2>
          <p className="mono suave">{r.cve}{ficha.en_kev && ' · ya se usa en ataques (CISA KEV)'}
            {r.epss != null && ` · EPSS ${(r.epss * 100).toFixed(1)} %`}
            {ficha.gravedad != null && ` · gravedad ${ficha.gravedad} de 10`}</p></div>
      </div>
      {impacto.afecta === 'no' && <p className="suave">Se descartó por versión en todos los equipos. No incluye parches del sistema operativo ni componentes que Argos no evalúa.</p>}
      {impacto.motivos.map((m) => <p key={m} className="aviso">{m}</p>)}
      {buscando && <p className="suave" role="status">{agotado
        ? 'La búsqueda todavía no respondió. Probá de nuevo en unos minutos.'
        : 'Buscando los datos del CVE en las fuentes…'}</p>}
      {r.estado === 'no_encontrada' && <p className="aviso">No encontré este CVE en CVE List. Eso no quiere decir que no exista la falla.</p>}
      {r.estado === 'no_lo_se' && <p className="aviso">{r.motivo}.</p>}

      {r.estado === 'encontrada' && <div className="tres">
        <div><h3>Qué es</h3>
          {ficha.descripcion ? <><p lang="en">{ficha.descripcion}</p><p className="suave">Texto de CVE List, en inglés.</p></>
            : <p className="suave">No hay una descripción guardada.</p>}</div>
        <div><h3>Qué podría hacer un atacante</h3>
          {ficha.atacante.map((f) => <p key={f}>{f}</p>)}</div>
        <div><h3>Cómo se corrige</h3>
          {ficha.correcciones.length === 0 && <p className="suave">No sé qué versión la corrige.</p>}
          {ficha.correcciones.map((c) => <p key={c.programa}><strong>{c.programa}</strong><br />{c.texto}.</p>)}</div>
      </div>}

      {impacto.afectados.length > 0 && <><h3>Equipos afectados ({impacto.afectados.length})</h3><Afectados quienes={impacto.afectados} empresa={empresa} /></>}
      {impacto.afecta !== 'no' && impacto.sin_confirmar.length > 0 && <details>
        <summary>Equipos sin poder confirmar ({impacto.sin_confirmar.length})</summary>
        <Afectados quienes={impacto.sin_confirmar} empresa={empresa} />
      </details>}

      {r.estado === 'encontrada' && <>
        <h3>De dónde sale</h3>
        <ul className="suave">{ficha.de_donde.map((f) =>
          <li key={f.nombre}>{f.nombre}: última actualización {fecha(f.ultimo_exito)}.</li>)}</ul>
        <p className="suave">Publicada: {fecha(ficha.publicada)}
          {ficha.kev_agregada && ` · En CISA KEV desde el ${fecha(ficha.kev_agregada)}`}</p>
      </>}
    </section>
  )
}

export function Cve({ empresa, cve }: { empresa: string; cve?: string }) {
  const [texto, escribir] = useState(cve ?? '')
  const [vuelta, buscarDeNuevo] = useState(0)
  const [estado, fijar] = useState<{ cve?: string; r?: RespuestaCve; error?: string; agotado?: boolean }>({})

  useEffect(() => {
    escribir(cve ?? '')
    fijar({ cve })
    if (!cve) return
    let vigente = true
    let reloj: number
    let intentos = 0
    const consultar = () => pedir<RespuestaCve>(`/empresas/${empresa}/cve/${encodeURIComponent(cve)}`).then(
      (r) => {
        if (!vigente) return
        const falta = r.estado === 'buscando' || !!r.falta_detalle
        const sigue = falta && ++intentos < INTENTOS
        fijar({ cve, r, agotado: falta && !sigue })
        if (sigue) reloj = window.setTimeout(consultar, 3000)
      },
      (e: Error) => vigente && fijar({ cve, error: e.message }),
    )
    consultar()
    return () => { vigente = false; clearTimeout(reloj) }
  }, [empresa, cve, vuelta])

  function enviar(e: FormEvent) {
    e.preventDefault()
    const pedido = texto.trim().toUpperCase()
    if (pedido === cve) buscarDeNuevo(vuelta + 1)
    else location.hash = `#/e/${empresa}/cve/${encodeURIComponent(pedido)}`
  }

  return (
    <>
      <h1>¿Esta falla nos afecta?</h1>
      <form className="buscador" onSubmit={enviar}>
        <input className="mono" value={texto} onChange={(e) => escribir(e.target.value)} placeholder="CVE-2023-4863"
          aria-label="Identificador CVE" required pattern="\s*[Cc][Vv][Ee]-\d{4}-\d{4,7}\s*" />
        <button className="boton">Buscar</button>
      </form>
      {estado.error && <p className="aviso" role="alert">{estado.error} No sé si los afecta.</p>}
      {estado.cve && !estado.r && !estado.error && <p className="suave" role="status">Mirando…</p>}
      {estado.r && estado.cve === cve && <Respuesta r={estado.r} empresa={empresa} agotado={!!estado.agotado} />}
    </>
  )
}
