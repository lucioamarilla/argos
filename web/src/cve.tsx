import { useEffect, useState, type FormEvent } from 'react'
import { pedir, type Afectado, type RespuestaCve } from './api'
import { Ojo, equipos, fecha } from './comunes'

const INTENTOS = 20   // cada 3 segundos

function Lista({ quienes, empresa }: { quienes: Afectado[]; empresa: string }) {
  return (
    <ul className="lineas">{quienes.map((q) => (
      <li key={q.equipo_id} className="fila-pc">
        <a className="mono" href={`#/e/${empresa}/pc/${q.equipo_id}`}>{q.nombre}</a>
        <span className="mono suave">{q.programas.map((p) => `${p.nombre} ${p.version ?? '(sin versión)'}`).join(', ') || 'sin programas'}</span>
      </li>
    ))}</ul>
  )
}

function Respuesta({ r, empresa, agotado }: { r: RespuestaCve; empresa: string; agotado: boolean }) {
  const { impacto } = r
  const titulo = impacto.afecta === 'si' ? `Sí, afecta a ${equipos(impacto.afectados.length)}.`
    : impacto.afecta === 'no' ? 'No afecta a los programas cargados.' : 'No lo sé.'
  const ojo = impacto.afecta === 'si' ? (r.en_kev ? 'alerta' : 'desactualizado')
    : impacto.afecta === 'no' ? 'sin_fallas_conocidas' : 'no_lo_se'
  return (
    <section aria-live="polite">
      <div className="encabezado-pc">
        <Ojo estado={ojo} ancho={96} />
        <div><h2 className="titular">{titulo}</h2>
          <p className="mono suave">{r.cve}{r.en_kev && ' · usada en ataques (CISA KEV)'}
            {r.epss != null && ` · EPSS ${(r.epss * 100).toFixed(1)} %`}</p></div>
      </div>
      {impacto.afecta === 'no' && <p className="suave">Se descartó por versión en todos los equipos. No incluye parches del sistema operativo ni componentes que Argos no evalúa.</p>}
      {impacto.motivos.map((m) => <p key={m} className="aviso">{m}</p>)}
      {r.estado === 'buscando' && <p className="suave" role="status">{agotado
        ? 'La búsqueda todavía no respondió. No lo sé: probá de nuevo en unos minutos.'
        : 'Buscando los datos del CVE en las fuentes…'}</p>}
      {r.estado === 'no_encontrada' && <p className="aviso">No encontré este CVE en CVE List. Eso no quiere decir que no exista la falla.</p>}
      {r.estado === 'no_lo_se' && <p className="aviso">{r.motivo}.</p>}
      {r.detalle?.descripcion && <><h3>Qué es</h3><p>{r.detalle.descripcion}</p>
        <p className="suave">Publicada: {fecha(r.detalle.publicada ?? null)} · Fuente: CVE List (en inglés)</p></>}
      {impacto.afectados.length > 0 && <><h3>Equipos afectados ({impacto.afectados.length})</h3><Lista quienes={impacto.afectados} empresa={empresa} /></>}
      {impacto.afecta !== 'no' && impacto.sin_confirmar.length > 0 && <details>
        <summary>Equipos sin poder confirmar ({impacto.sin_confirmar.length})</summary>
        <Lista quienes={impacto.sin_confirmar} empresa={empresa} />
      </details>}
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
        const sigue = r.estado === 'buscando' && ++intentos < INTENTOS
        fijar({ cve, r, agotado: r.estado === 'buscando' && !sigue })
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
