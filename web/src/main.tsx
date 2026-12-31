import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/bricolage-grotesque/700.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/600.css'
import '@fontsource/jetbrains-mono/400.css'
import './estilos.css'
import { CambiarClave, ClaveNueva, Entrar, Solicitar } from './acceso'
import { pedir, type Sesion } from './api'
import { Cargar } from './cargar'
import { Logo } from './comunes'
import { Cve } from './cve'
import { Fuentes } from './fuentes'
import { Grupo, Grupos } from './grupos'
import { Historial } from './historial'
import { Inicio } from './inicio'
import { Pc } from './pc'
import { Reportes } from './reporte'
import { Solicitudes } from './solicitudes'
import { Usuarios } from './usuarios'

function usarRuta() {
  const [hash, fijar] = useState(location.hash)
  useEffect(() => {
    const cambio = () => { fijar(location.hash); window.scrollTo(0, 0) }
    addEventListener('hashchange', cambio)
    return () => removeEventListener('hashchange', cambio)
  }, [])
  return hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent)
}

function App() {
  const [raiz, detalle] = usarRuta()
  const pagina = raiz || 'inicio'
  // undefined: preguntando; null: hay que entrar.
  const [sesion, fijar] = useState<Sesion | null>()

  useEffect(() => {
    const afuera = () => fijar(null)
    addEventListener('sin-sesion', afuera)
    pedir<Sesion>('/sesion').then(fijar, afuera)
    return () => removeEventListener('sin-sesion', afuera)
  }, [])

  async function salir() {
    await pedir('/sesion', { method: 'DELETE' }).catch(() => undefined)
    location.hash = ''
    fijar(null)
  }

  // El enlace del correo funciona haya o no una sesión abierta.
  if (pagina === 'clave-nueva' && detalle) return <main><ClaveNueva key={detalle} token={detalle} /></main>
  if (sesion === undefined) return <main><p className="suave" role="status">Mirando…</p></main>
  if (sesion === null) return <main>{pagina === 'solicitar' ? <Solicitar /> : <Entrar alEntrar={fijar} />}</main>

  const admin = sesion.rol === 'administrador'
  const seccion = pagina === 'pc' ? 'grupos' : pagina
  const enlace = (destino: string, texto: string) =>
    <a href={`#/${destino}`} aria-current={seccion === destino ? 'page' : undefined}>{texto}</a>

  function contenido() {
    if (sesion!.debe_cambiar) return <CambiarClave provisoria alCambiar={fijar} />
    if (pagina === 'grupos') return detalle ? <Grupo key={detalle} grupo={detalle} /> : <Grupos />
    if (pagina === 'pc' && detalle) return <Pc key={detalle} equipo={detalle} />
    if (pagina === 'historial') return <Historial />
    if (pagina === 'reportes') return <Reportes key={detalle} grupo={detalle} />
    if (pagina === 'cargar' && admin) return <Cargar empresa={sesion!.empresa} />
    if (pagina === 'usuarios' && admin) return <Usuarios />
    if (pagina === 'solicitudes' && sesion!.revisor) return <Solicitudes />
    if (pagina === 'clave') return <CambiarClave provisoria={false} alCambiar={fijar} />
    if (pagina === 'cve') return <Cve cve={detalle} />
    if (pagina === 'fuentes') return <Fuentes puedeActualizar={admin} />
    return <Inicio />
  }

  return (
    <>
      <header>
        <a className="marca" href="#/"><Logo /> argos</a>
        {!sesion.debe_cambiar && <nav aria-label="Secciones">
          {enlace('inicio', 'Inicio')}
          {enlace('grupos', 'Grupos')}
          {enlace('cve', '¿Nos afecta?')}
          {enlace('historial', 'Historial')}
          {enlace('reportes', 'Reportes')}
          {enlace('fuentes', 'Fuentes')}
          {admin && enlace('usuarios', 'Usuarios')}
          {sesion.revisor && enlace('solicitudes', 'Solicitudes')}
        </nav>}
        <div className="derecha">
          <span className="quien"><strong>{sesion.empresa}</strong><small><a href="#/clave">{sesion.nombre}</a> · <button className="enlace" onClick={salir}>Salir</button></small></span>
          {admin && !sesion.debe_cambiar && <a className="boton" href="#/cargar">Cargar equipos</a>}
        </div>
      </header>
      <main>{contenido()}</main>
    </>
  )
}

createRoot(document.getElementById('raiz')!).render(<StrictMode><App /></StrictMode>)
