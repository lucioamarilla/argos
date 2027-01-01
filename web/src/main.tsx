import { StrictMode, useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/bricolage-grotesque/700.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/600.css'
import '@fontsource/jetbrains-mono/400.css'
import './estilos.css'
import { fijarIdioma, idioma, SelectorIdioma, t, type Idioma } from './idioma'
import { transicion } from './transicion'
import { CambiarClave, CambiarCorreo, CrearCuenta, Entrar, Olvide, Portada } from './acceso'
import { olvidar, pedir, type Fallo, type Sesion } from './api'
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
  return hash.replace(/^#\/?/, '').split('/').map(decodificar)
}

// Un hash mal escrito no puede dejar la página en blanco.
function decodificar(parte: string) {
  try { return decodeURIComponent(parte) } catch { return parte }
}

function App() {
  const [raiz, detalle] = usarRuta()
  const pagina = raiz || 'inicio'
  // undefined: preguntando; null: hay que entrar.
  const [sesion, fijarSesion] = useState<Sesion | null>()
  // Solo para volver a dibujar: lo escrito en los formularios se conserva.
  const [, fijarLengua] = useState(idioma())
  // Elegido en la entrada: al entrar se guarda en la cuenta. Si no, manda el de la cuenta.
  const elegido = useRef(false)
  const guardarIdioma = (i: Idioma) => pedir('/sesion/idioma', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ idioma: i }) }).catch(() => undefined)

  const [falla, fijarFalla] = useState('')
  const [sinSalir, fijarSinSalir] = useState('')
  const [menu, abrirMenu] = useState(false)
  const botonMenu = useRef<HTMLButtonElement>(null)

  // Se funde solo al entrar o salir, no al refrescar los datos de la sesión.
  const adentro = useRef<boolean>(undefined)
  const fijar = useCallback((s: Sesion | null) => {
    if (s) {
      if (elegido.current) void guardarIdioma(idioma())
      else { fijarIdioma(s.idioma); fijarLengua(s.idioma) }
      elegido.current = false
    }
    // Nada leído en una sesión puede verse en otra.
    if (!s || !adentro.current) { olvidar(); abrirMenu(false); fijarSinSalir('') }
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
    return () => removeEventListener('sin-sesion', afuera)
  }, [fijar])

  // Solo un 401 quiere decir que hay que entrar: con cualquier otro error no se sabe.
  const preguntar = useCallback(() => {
    fijarFalla('')
    pedir<Sesion>('/sesion').then(fijar, (e: Fallo) => e.estado === 401 ? fijar(null) : fijarFalla(e.message))
  }, [fijar])
  useEffect(preguntar, [preguntar])

  useEffect(() => { abrirMenu(false); fijarSinSalir('') }, [raiz, detalle])
  useEffect(() => {
    if (!menu) return
    const tecla = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      abrirMenu(false)
      botonMenu.current?.focus()
    }
    addEventListener('keydown', tecla)
    return () => removeEventListener('keydown', tecla)
  }, [menu])

  async function salir() {
    fijarSinSalir('')
    try {
      await pedir('/sesion', { method: 'DELETE' })
    } catch (e) {
      // La sesión puede seguir abierta: no se finge la salida.
      if ((e as Fallo).estado !== 401) { abrirMenu(false); return fijarSinSalir((e as Error).message) }
    }
    location.hash = ''
    fijar(null)
  }

  if (sesion === undefined) return <main>{falla ? <>
    <p className="aviso" role="alert">{falla} {t('No sé cómo están tus equipos.')}</p>
    <button className="boton" onClick={preguntar}>{t('Reintentar')}</button>
  </> : <p className="suave mirando" role="status">{t('Mirando…')}</p>}</main>
  const selector = <SelectorIdioma alElegir={elegirIdioma} />
  if (sesion === null) {
    const entrar = (s: Sesion) => { location.hash = ''; fijar(s) }
    return <main className="entrada"><Portada>
      <div className="idioma-entrada">{selector}</div>
      {pagina === 'registro' ? <CrearCuenta alEntrar={entrar} /> : pagina === 'olvide' ? <Olvide alEntrar={entrar} /> : <Entrar alEntrar={fijar} />}
    </Portada></main>
  }

  const admin = sesion.rol === 'administrador'
  const seccion = pagina === 'pc' ? 'grupos' : pagina
  const enlace = (destino: string, texto: string) =>
    <a href={`#/${destino}`} aria-current={seccion === destino ? 'page' : undefined}>{texto}</a>

  function contenido() {
    if (sesion!.debe_cambiar) return <Portada><CambiarClave provisoria alCambiar={fijar} /></Portada>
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
        <button ref={botonMenu} type="button" className="menu-boton" aria-expanded={menu} aria-controls="menu" aria-label={menu ? t('Cerrar menú') : t('Abrir menú')} onClick={() => abrirMenu(!menu)}>
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" aria-hidden="true">
            <path d={menu ? 'M6 6L18 18M18 6L6 18' : 'M4 7H20M4 12H20M4 17H20'} />
          </svg>
        </button>
        {/* El clic también cierra: un enlace a la pantalla actual no cambia la ruta. */}
        <div id="menu" className={menu ? 'menu abierto' : 'menu'} onClick={(e) => { if ((e.target as Element).closest('a')) abrirMenu(false) }}>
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
        </div>
      </header>
      <main className={sesion.debe_cambiar ? 'entrada' : undefined}>
        {sinSalir && <p className="aviso" role="alert">{sinSalir} {t('No pude confirmar que la sesión se cerró.')}</p>}
        {contenido()}
      </main>
    </>
  )
}

createRoot(document.getElementById('raiz')!).render(<StrictMode><App /></StrictMode>)
