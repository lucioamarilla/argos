import { StrictMode, useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/bricolage-grotesque/700.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/600.css'
import '@fontsource/jetbrains-mono/400.css'
import './estilos.css'
import { fijarIdioma, idioma, SelectorIdioma, t, type Idioma } from './idioma'
import { transicion } from './transicion'
import { CambiarClave, CambiarCorreo, CrearCuenta, Entrar, Olvide } from './acceso'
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
import { Usuarios } from './usuarios'

function usarRuta() {
  const [hash, fijar] = useState(location.hash)
  useEffect(() => {
    const cambio = () => transicion(() => { fijar(location.hash); window.scrollTo(0, 0) })
    addEventListener('hashchange', cambio)
    return () => removeEventListener('hashchange', cambio)
  }, [])
  return hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent)
}

function App() {
  const [raiz, detalle] = usarRuta()
  const pagina = raiz || 'inicio'
  // undefined: preguntando; null: hay que entrar.
  const [sesion, fijarSesion] = useState<Sesion | null>()
  const [lengua, fijarLengua] = useState(idioma())
  // Elegido en la entrada: al entrar se guarda en la cuenta. Si no, manda el de la cuenta.
  const elegido = useRef(false)
  const guardarIdioma = (i: Idioma) => pedir('/sesion/idioma', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ idioma: i }) }).catch(() => undefined)

  // Se funde solo al entrar o salir, no al refrescar los datos de la sesión.
  const adentro = useRef<boolean>(undefined)
  const fijar = useCallback((s: Sesion | null) => {
    if (s) {
      if (elegido.current) void guardarIdioma(idioma())
      else { fijarIdioma(s.idioma); fijarLengua(s.idioma) }
      elegido.current = false
    }
    const cambia = adentro.current !== undefined && adentro.current !== !!s
    adentro.current = !!s
    if (cambia) transicion(() => fijarSesion(s))
    else fijarSesion(s)
  }, [])

  function elegirIdioma(i: Idioma) {
    fijarIdioma(i)
    fijarLengua(i)
    if (sesion) void guardarIdioma(i)
    else elegido.current = true
  }

  useEffect(() => {
    const afuera = () => fijar(null)
    addEventListener('sin-sesion', afuera)
    pedir<Sesion>('/sesion').then(fijar, afuera)
    return () => removeEventListener('sin-sesion', afuera)
  }, [fijar])

  async function salir() {
    await pedir('/sesion', { method: 'DELETE' }).catch(() => undefined)
    location.hash = ''
    fijar(null)
  }

  if (sesion === undefined) return <main><p className="suave" role="status">{t('Mirando…')}</p></main>
  const selector = <SelectorIdioma alElegir={elegirIdioma} />
  if (sesion === null) return <main><div className="idioma-entrada">{selector}</div>{pagina === 'registro' ? <CrearCuenta alEntrar={(s) => { location.hash = ''; fijar(s) }} /> : pagina === 'olvide' ? <Olvide alEntrar={(s) => { location.hash = ''; fijar(s) }} /> : <Entrar alEntrar={fijar} />}</main>

  const admin = sesion.rol === 'administrador'
  const seccion = pagina === 'pc' ? 'grupos' : pagina
  const enlace = (destino: string, texto: string) =>
    <a href={`#/${destino}`} aria-current={seccion === destino ? 'page' : undefined}>{texto}</a>

  function contenido() {
    if (sesion!.debe_cambiar) return <CambiarClave provisoria alCambiar={fijar} />
    if (pagina === 'grupos') return detalle ? <Grupo key={detalle} grupo={detalle} /> : <Grupos />
    if (pagina === 'pc' && detalle) return <Pc key={detalle} equipo={detalle} puedeCargar={admin} />
    if (pagina === 'historial') return <Historial puedeCargar={admin} />
    if (pagina === 'reportes') return <Reportes key={detalle} grupo={detalle} />
    if (pagina === 'cargar' && admin) return <Cargar empresa={sesion!.empresa} />
    if (pagina === 'usuarios' && admin) return <Usuarios />
    if (pagina === 'clave') return <><CambiarClave provisoria={false} alCambiar={fijar} /><CambiarCorreo actual={sesion!.correo} alCambiar={fijar} /></>
    if (pagina === 'cve') return <Cve cve={detalle} />
    if (pagina === 'fuentes') return <Fuentes puedeActualizar={admin} />
    return <Inicio puedeCargar={admin} />
  }

  return (
    <>
      <header>
        <a className="marca" href="#/"><Logo /> argos</a>
        {!sesion.debe_cambiar && <nav aria-label={t('Secciones')}>
          {enlace('inicio', t('Inicio'))}
          {enlace('grupos', t('Grupos'))}
          {enlace('cve', t('¿Nos afecta?'))}
          {enlace('historial', t('Historial'))}
          {enlace('reportes', t('Reportes'))}
          {enlace('fuentes', t('Fuentes'))}
          {admin && enlace('usuarios', t('Usuarios'))}
        </nav>}
        <div className="derecha">
          <SelectorIdioma alElegir={elegirIdioma} corto />
          <span className="quien"><strong>{sesion.empresa}</strong><small><a href="#/clave">{sesion.nombre}</a> · <button className="enlace" onClick={salir}>{t('Salir')}</button></small></span>
          {admin && !sesion.debe_cambiar && <a className="boton" href="#/cargar">{t('Cargar equipos')}</a>}
        </div>
      </header>
      <main key={lengua}>{contenido()}</main>
    </>
  )
}

createRoot(document.getElementById('raiz')!).render(<StrictMode><App /></StrictMode>)
