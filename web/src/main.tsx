import { StrictMode, useEffect, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/bricolage-grotesque/700.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/600.css'
import '@fontsource/jetbrains-mono/400.css'
import './estilos.css'
import { pedir, type Empresa } from './api'
import { Cargar } from './cargar'
import { Logo } from './comunes'
import { Cve } from './cve'
import { Fuentes } from './fuentes'
import { Grupo, Grupos } from './grupos'
import { Historial } from './historial'
import { Inicio } from './inicio'
import { Pc } from './pc'
import { Reportes } from './reporte'

const GUARDADA = 'argos.empresa'

function usarRuta() {
  const [hash, fijar] = useState(location.hash)
  useEffect(() => {
    const cambio = () => { fijar(location.hash); window.scrollTo(0, 0) }
    addEventListener('hashchange', cambio)
    return () => removeEventListener('hashchange', cambio)
  }, [])
  return hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent)
}

function NuevaEmpresa({ alCrear }: { alCrear: (e: Empresa) => void }) {
  const [nombre, escribir] = useState('')
  const [error, fijarError] = useState('')
  async function enviar(e: FormEvent) {
    e.preventDefault()
    try {
      alCrear(await pedir<Empresa>('/empresas', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nombre }),
      }))
      escribir('')
      fijarError('')
    } catch (problema) {
      fijarError((problema as Error).message)
    }
  }
  return (
    <form className="buscador" onSubmit={enviar}>
      <input value={nombre} onChange={(e) => escribir(e.target.value)} maxLength={128} required
        placeholder="Nombre de la empresa" aria-label="Nombre de la empresa nueva" />
      <button className="boton">Crear empresa</button>
      {error && <span className="aviso" role="alert">{error}</span>}
    </form>
  )
}

function App() {
  const [raiz, id, pagina = 'inicio', detalle] = usarRuta()
  const [empresas, fijar] = useState<Empresa[]>()
  const [error, fijarError] = useState('')

  useEffect(() => {
    pedir<Empresa[]>('/empresas').then(fijar, (e: Error) => fijarError(e.message))
  }, [])

  const empresa = raiz === 'e' ? empresas?.find((e) => e.empresa_id === id)
    : empresas?.find((e) => e.empresa_id === localStorage.getItem(GUARDADA)) ?? empresas?.[0]
  useEffect(() => { if (empresa) localStorage.setItem(GUARDADA, empresa.empresa_id) }, [empresa])

  const base = `#/e/${empresa?.empresa_id}`
  const seccion = raiz === 'fuentes' ? 'fuentes' : pagina === 'pc' ? 'grupos' : pagina
  const enlace = (destino: string, texto: string, href = `${base}/${destino}`) =>
    <a href={href} aria-current={seccion === destino ? 'page' : undefined}>{texto}</a>

  function contenido() {
    if (error) return <p className="aviso" role="alert">{error}</p>
    if (!empresas) return <p className="suave" role="status">Mirando…</p>
    if (raiz === 'fuentes') return <Fuentes empresa={empresa?.empresa_id} />
    if (raiz === 'nueva' || !empresas.length) return <>
      <Logo tamano={88} />
      <h1>{empresas.length ? 'Nueva empresa' : 'Argos todavía no ve ningún equipo.'}</h1>
      <p className="suave">Creá la empresa y después cargá sus equipos.</p>
      <NuevaEmpresa alCrear={(e) => { fijar([...empresas, e]); location.hash = `#/e/${e.empresa_id}/cargar` }} />
    </>
    if (!empresa) return <p className="aviso">No existe esa empresa. <a href="#/">Volver</a></p>
    const e = empresa.empresa_id
    // La clave fuerza a empezar de cero al cambiar de empresa.
    if (pagina === 'grupos') return detalle ? <Grupo key={detalle} empresa={e} grupo={detalle} /> : <Grupos key={e} empresa={e} />
    if (pagina === 'pc' && detalle) return <Pc key={detalle} empresa={e} equipo={detalle} />
    if (pagina === 'historial') return <Historial key={e} empresa={e} />
    if (pagina === 'reportes') return <Reportes key={e + detalle} empresa={e} grupo={detalle} />
    if (pagina === 'cargar') return <Cargar key={e} empresa={empresa} />
    if (pagina === 'cve') return <Cve key={e} empresa={e} cve={detalle} />
    return <Inicio key={e} empresa={e} />
  }

  return (
    <>
      <header>
        <a className="marca" href="#/"><Logo /> argos</a>
        {empresa && <nav aria-label="Secciones">
          {enlace('inicio', 'Inicio')}
          {enlace('grupos', 'Grupos')}
          {enlace('cve', '¿Nos afecta?')}
          {enlace('historial', 'Historial')}
          {enlace('reportes', 'Reportes')}
          {enlace('fuentes', 'Fuentes', '#/fuentes')}
        </nav>}
        {empresa && <div className="derecha">
          <select aria-label="Empresa" value={empresa.empresa_id}
            onChange={(e) => { location.hash = e.target.value ? `#/e/${e.target.value}/inicio` : '#/nueva' }}>
            {empresas!.map((e) => <option key={e.empresa_id} value={e.empresa_id}>{e.nombre}</option>)}
            <option value="">+ Nueva empresa</option>
          </select>
          <a className="boton" href={`${base}/cargar`}>Cargar equipos</a>
        </div>}
      </header>
      <main>{contenido()}</main>
    </>
  )
}

createRoot(document.getElementById('raiz')!).render(<StrictMode><App /></StrictMode>)
