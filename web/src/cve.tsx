import { useEffect, useState, type FormEvent } from 'react'
import { pedir, type Afectado, type RespuestaCve } from './api'
import { Ojo, equipos, fecha } from './comunes'
import { idioma, t } from './idioma'

const INTENTOS = 20   // cada 3 segundos

function Afectados({ quienes }: { quienes: Afectado[] }) {
  return (
    <div className="desliza"><table>
      <thead><tr><th>{t('Equipo')}</th><th>{t('Grupo')}</th><th>{t('Programa')}</th><th>{t('Instalada')}</th><th>{t('Corrige')}</th></tr></thead>
      <tbody>{quienes.flatMap((q) => (q.programas.length ? q.programas : [null]).map((p, i) => (
        <tr key={`${q.equipo_id}-${i}`}>
          <td className="mono"><a href={`#/pc/${q.equipo_id}`}>{q.nombre}</a></td>
          <td>{q.grupo}</td>
          <td>{p ? p.nombre : t('sin programas')}</td>
          <td className="mono">{p ? p.version ?? t('sin versión') : '—'}</td>
          <td className="mono">{p?.corrige ?? t('no lo sé')}</td>
        </tr>
      )))}</tbody>
    </table></div>
  )
}

function Respuesta({ r, agotado }: { r: RespuestaCve; agotado: boolean }) {
  const { impacto, ficha } = r
  const titulo = impacto.afecta === 'si' ? t('Sí, afecta a {equipos}.', { equipos: equipos(impacto.afectados.length) })
    : impacto.afecta === 'no' ? t('No afecta a los programas cargados.') : t('No lo sé si los afecta.')
  const ojo = impacto.afecta === 'si' ? (r.en_kev ? 'alerta' : 'desactualizado')
    : impacto.afecta === 'no' ? 'sin_fallas_conocidas' : 'no_lo_se'
  const buscando = r.estado === 'buscando' || r.falta_detalle
  return (
    <section aria-live="polite">
      <div className="encabezado-pc">
        <Ojo estado={ojo} ancho={96} />
        <div><h2 className="titular">{titulo}</h2>
          <p className="mono suave">{r.cve}{ficha.en_kev && ` · ${t('ya se usa en ataques (CISA KEV)')}`}
            {r.epss != null && ` · EPSS ${(r.epss * 100).toFixed(1)} %`}
            {ficha.gravedad != null && ` · ${t('gravedad {n} de 10', { n: ficha.gravedad })}`}</p></div>
      </div>
      {impacto.afecta === 'no' && <p className="suave">{t('Se descartó por versión en todos los equipos. No incluye parches del sistema operativo ni componentes que Argos no evalúa.')}</p>}
      {impacto.motivos.map((m) => <p key={m} className="aviso">{m}</p>)}
      {buscando && <p className="suave" role="status">{agotado
        ? t('La búsqueda todavía no respondió. Probá de nuevo en unos minutos.')
        : t('Buscando los datos del CVE en las fuentes…')}</p>}
      {r.estado === 'no_encontrada' && <p className="aviso">{t('No encontré este CVE en CVE List. Eso no quiere decir que no exista la falla.')}</p>}
      {r.estado === 'no_lo_se' && <p className="aviso">{r.motivo}.</p>}

      {r.estado === 'encontrada' && <div className="tres">
        <div><h3>{t('Qué es')}</h3>
          {ficha.descripcion ? <><p lang="en">{ficha.descripcion}</p><p className="suave">{t('Texto de CVE List, en inglés.')}</p></>
            : <p className="suave">{t('No hay una descripción guardada.')}</p>}</div>
        <div><h3>{t('Qué podría hacer un atacante')}</h3>
          {ficha.atacante.map((f) => <p key={f}>{f}</p>)}</div>
        <div><h3>{t('Cómo se corrige')}</h3>
          {ficha.correcciones.length === 0 && <p className="suave">{t('No sé qué versión la corrige.')}</p>}
          {ficha.correcciones.map((c) => <p key={c.programa}><strong>{c.programa}</strong><br />{c.texto}.</p>)}</div>
      </div>}

      {impacto.afectados.length > 0 && <><h3>{t('Equipos afectados')} ({impacto.afectados.length})</h3><Afectados quienes={impacto.afectados} /></>}
      {impacto.afecta !== 'no' && impacto.sin_confirmar.length > 0 && <details>
        <summary>{t('Equipos sin poder confirmar')} ({impacto.sin_confirmar.length})</summary>
        <Afectados quienes={impacto.sin_confirmar} />
      </details>}

      {r.estado === 'encontrada' && <>
        <h3>{t('De dónde sale')}</h3>
        <ul className="suave">{ficha.de_donde.map((f) =>
          <li key={f.nombre}>{f.nombre}: {t('última actualización')} {fecha(f.ultimo_exito)}.</li>)}</ul>
        <p className="suave">{t('Publicada')}: {fecha(ficha.publicada)}
          {ficha.kev_agregada && ` · ${t('En CISA KEV desde el {fecha}', { fecha: fecha(ficha.kev_agregada) })}`}</p>
      </>}
    </section>
  )
}

export function Cve({ cve }: { cve?: string }) {
  const [texto, escribir] = useState(cve ?? '')
  const [vuelta, buscarDeNuevo] = useState(0)
  const [estado, fijar] = useState<{ cve?: string; vuelta?: number; r?: RespuestaCve; error?: string; agotado?: boolean }>({})
  const lengua = idioma()

  useEffect(() => { escribir(cve ?? '') }, [cve])
  useEffect(() => {
    // Si solo cambió el idioma, la respuesta sigue a la vista mientras llega la traducida.
    fijar((v) => v.cve === cve && v.vuelta === vuelta ? v : { cve, vuelta })
    if (!cve) return
    let vigente = true
    let reloj: number
    let intentos = 0
    const consultar = () => pedir<RespuestaCve>(`/cve/${encodeURIComponent(cve)}`).then(
      (r) => {
        if (!vigente) return
        const falta = r.estado === 'buscando' || !!r.falta_detalle
        const sigue = falta && ++intentos < INTENTOS
        fijar({ cve, vuelta, r, agotado: falta && !sigue })
        if (sigue) reloj = window.setTimeout(consultar, 3000)
      },
      (e: Error) => vigente && fijar({ cve, vuelta, error: e.message }),
    )
    consultar()
    return () => { vigente = false; clearTimeout(reloj) }
  }, [cve, vuelta, lengua])

  function enviar(e: FormEvent) {
    e.preventDefault()
    const pedido = texto.trim().toUpperCase()
    if (pedido === cve) buscarDeNuevo(vuelta + 1)
    else location.hash = `#/cve/${encodeURIComponent(pedido)}`
  }

  return (
    <>
      <h1>{t('¿Esta falla nos afecta?')}</h1>
      <form className="buscador" onSubmit={enviar}>
        <input className="mono" value={texto} onChange={(e) => escribir(e.target.value)} placeholder="CVE-2023-4863"
          aria-label={t('Identificador CVE')} required pattern="\s*[Cc][Vv][Ee]-\d{4}-\d{4,7}\s*" />
        <button className="boton">{t('Buscar')}</button>
      </form>
      {estado.error && <p className="aviso" role="alert">{estado.error} {t('No sé si los afecta.')}</p>}
      {estado.cve && !estado.r && !estado.error && <p className="suave mirando" role="status">{t('Mirando…')}</p>}
      {estado.r && estado.cve === cve && <Respuesta r={estado.r} agotado={!!estado.agotado} />}
    </>
  )
}
