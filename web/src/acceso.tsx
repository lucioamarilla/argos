import { useState, type FormEvent, type ReactNode } from 'react'
import { pedir, usar, type Sesion } from './api'
import { CampoCodigo, Clave, Logo } from './comunes'
import { t } from './idioma'
import { Tinta } from './tinta'
import { transicion } from './transicion'

const json = (method: string, cuerpo: object) =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })
type ConCodigo = Sesion | { codigo_requerido: true }

/** La tinta a la izquierda y el formulario a la derecha. */
export function Portada({ children }: { children: ReactNode }) {
  return (
    <div className="portada">
      <div className="portada-marca"><Tinta /><p aria-hidden="true">argos</p></div>
      <div className="portada-panel">{children}</div>
    </div>
  )
}

/** Un solo pedido a la vez y el error a la vista. */
function usarEnvio() {
  const [aviso, avisar] = useState('')
  const [esperando, esperar] = useState(false)
  async function hacer(e: FormEvent, pedido: () => Promise<void>) {
    e.preventDefault()
    esperar(true)
    avisar('')
    try {
      await pedido()
    } catch (problema) {
      avisar((problema as Error).message)
    } finally {
      esperar(false)
    }
  }
  return { aviso, avisar, esperando, hacer }
}

export function Entrar({ alEntrar }: { alEntrar: (s: Sesion) => void }) {
  const [correo, escribirCorreo] = useState('')
  const [clave, escribirClave] = useState('')
  const [codigo, escribirCodigo] = useState('')
  const [pideCodigo, pedirlo] = useState(false)
  const { aviso, esperando, hacer } = usarEnvio()
  const registro = usar<{ disponible: boolean; soporte: string }>('/registro')
  const entrar = async () => {
    const r = await pedir<ConCodigo>('/sesion', json('POST', { correo, clave, codigo: pideCodigo ? codigo : '' }))
    if ('codigo_requerido' in r) transicion(() => pedirlo(true))
    else alEntrar(r)
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, entrar)}>
      <Logo tamano={72} />
      <h1>{pideCodigo ? t('Confirmá que sos vos') : t('Entrá a tu panel')}</h1>
      {pideCodigo ? <>
        <p className="suave">{t('Es la primera vez desde este navegador. Mandamos un código a {correo}.', { correo })}</p>
        <CampoCodigo valor={codigo} alEscribir={escribirCodigo} />
      </> : <>
        <label>{t('Correo')}<input type="email" autoComplete="username" required maxLength={256} value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
        <Clave etiqueta={t('Clave')} valor={clave} alEscribir={escribirClave} />
      </>}
      <button className="boton" disabled={esperando}>{t('Entrar')}</button>
      {aviso && <p className="aviso" role="alert">{aviso}</p>}
      {pideCodigo ? <button type="button" className="enlace" onClick={() => transicion(() => { pedirlo(false); escribirCodigo('') })}>{t('Volver')}</button> : <>
        {registro.datos?.disponible && <>
          <div className="enlaces">
            <a href="#/olvide">{t('Olvidé mi contraseña')}</a>
            <a href="#/registro">{t('Crear una cuenta para mi empresa')}</a>
          </div>
        </>}
        <p className="suave">{t('¿Tu empresa ya usa Argos? Pedí la cuenta a su administrador.')}</p>
        {registro.datos?.soporte && <p className="suave">{t('Soporte')}: <a href={`mailto:${registro.datos.soporte}`}>{registro.datos.soporte}</a></p>}
      </>}
    </form>
  )
}

export function Olvide({ alEntrar }: { alEntrar: (s: Sesion) => void }) {
  const [correo, escribirCorreo] = useState('')
  const [codigo, escribirCodigo] = useState('')
  const [nueva, escribirNueva] = useState('')
  const [otra, escribirOtra] = useState('')
  const [enviado, marcar] = useState(false)
  const { aviso, esperando, hacer } = usarEnvio()
  const mandar = async () => {
    await pedir('/recuperar', json('POST', { correo }))
    transicion(() => marcar(true))
  }
  const cambiar = async () => {
    if (nueva !== otra) throw new Error(t('Las dos claves no coinciden.'))
    alEntrar(await pedir<Sesion>('/recuperar/confirmar', json('POST', { correo, codigo, nueva })))
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, enviado ? cambiar : mandar)}>
      <h1>{enviado ? t('Elegí una clave nueva') : t('Olvidé mi contraseña')}</h1>
      {enviado ? <>
        <p className="suave">{t('Si {correo} tiene una cuenta, le llegó un código. Vale 10 minutos.', { correo })}</p>
        <CampoCodigo valor={codigo} alEscribir={escribirCodigo} />
        <Clave etiqueta={t('Clave nueva (mínimo 12 caracteres)')} valor={nueva} alEscribir={escribirNueva} nueva />
        <Clave etiqueta={t('Repetila')} valor={otra} alEscribir={escribirOtra} nueva />
      </> : <label>{t('Tu correo')}<input type="email" required maxLength={256} autoComplete="username" value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>}
      <button className="boton" disabled={esperando}>{enviado ? t('Guardar y entrar') : t('Enviar código')}</button>
      {aviso && <p className="aviso" role="alert">{aviso}</p>}
      <p><a href="#/">{t('Volver a la entrada')}</a></p>
    </form>
  )
}

export function CambiarClave({ provisoria, alCambiar }: { provisoria: boolean; alCambiar: (s: Sesion) => void }) {
  const [actual, escribirActual] = useState('')
  const [nueva, escribirNueva] = useState('')
  const [otra, escribirOtra] = useState('')
  const [codigo, escribirCodigo] = useState('')
  const [pideCodigo, pedirlo] = useState(false)
  const { aviso, avisar, esperando, hacer } = usarEnvio()
  const guardar = async () => {
    if (nueva !== otra) throw new Error(t('Las dos claves nuevas no coinciden.'))
    const r = await pedir<ConCodigo>('/sesion/clave', json('PUT', { actual, nueva, codigo: pideCodigo ? codigo : '' }))
    if ('codigo_requerido' in r) return pedirlo(true)
    alCambiar(r)
    avisar(t('Clave cambiada.'))
    pedirlo(false)
    escribirActual(''); escribirNueva(''); escribirOtra(''); escribirCodigo('')
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, guardar)}>
      <h1>{provisoria ? t('Elegí tu clave') : t('Cambiar mi clave')}</h1>
      {provisoria && <p className="suave">{t('La que te dieron es provisoria.')}</p>}
      <Clave etiqueta={t('Clave actual')} valor={actual} alEscribir={escribirActual} />
      <Clave etiqueta={t('Clave nueva (mínimo 12 caracteres)')} valor={nueva} alEscribir={escribirNueva} nueva />
      <Clave etiqueta={t('Repetila')} valor={otra} alEscribir={escribirOtra} nueva />
      {pideCodigo && <div className="entra"><CampoCodigo valor={codigo} alEscribir={escribirCodigo} /></div>}
      <button className="boton" disabled={esperando}>{pideCodigo ? t('Confirmar') : t('Guardar')}</button>
      {aviso && <p className="aviso" role="status">{aviso}</p>}
    </form>
  )
}

export function CambiarCorreo({ actual, alCambiar }: { actual: string; alCambiar: (s: Sesion) => void }) {
  const [correo, escribirCorreo] = useState('')
  const [clave, escribirClave] = useState('')
  const [codigo, escribirCodigo] = useState('')
  const [pideCodigo, pedirlo] = useState(false)
  const { aviso, avisar, esperando, hacer } = usarEnvio()
  const guardar = async () => {
    if (!pideCodigo) {
      await pedir('/sesion/correo', json('PUT', { correo, clave }))
      return pedirlo(true)
    }
    alCambiar(await pedir<Sesion>('/sesion/correo/confirmar', json('POST', { codigo })))
    avisar(t('Correo cambiado.'))
    pedirlo(false)
    escribirCorreo(''); escribirClave(''); escribirCodigo('')
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, guardar)}>
      <h2>{t('Cambiar mi correo')}</h2>
      <p className="suave">{t('Hoy entrás con {correo}.', { correo: actual })}</p>
      {pideCodigo ? <div className="entra"><CampoCodigo valor={codigo} alEscribir={escribirCodigo} /></div> : <>
        <label>{t('Correo nuevo')}<input type="email" required maxLength={256} value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
        <Clave etiqueta={t('Tu clave')} valor={clave} alEscribir={escribirClave} />
      </>}
      <button className="boton" disabled={esperando}>{pideCodigo ? t('Confirmar') : t('Enviar código al correo nuevo')}</button>
      {aviso && <p className="aviso" role="status">{aviso}</p>}
    </form>
  )
}

const enviarJson = <T,>(ruta: string, cuerpo: object) =>
  pedir<T>(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })

export function CrearCuenta({ alEntrar }: { alEntrar: (s: Sesion) => void }) {
  const [nombre, escribirNombre] = useState('')
  const [correo, escribirCorreo] = useState('')
  const [empresa, escribirEmpresa] = useState('')
  const [codigo, escribirCodigo] = useState('')
  const [nueva, escribirNueva] = useState('')
  const [otra, escribirOtra] = useState('')
  const [token, fijarToken] = useState('')
  const [paso, ir] = useState<'datos' | 'codigo' | 'clave'>('datos')
  const [error, fijarError] = useState('')
  const [esperando, esperar] = useState(false)

  async function hacer(e: FormEvent, pedido: () => Promise<void>) {
    e.preventDefault()
    esperar(true)
    fijarError('')
    try {
      await pedido()
    } catch (problema) {
      fijarError((problema as Error).message)
    } finally {
      esperar(false)
    }
  }
  const pedirCodigo = async () => {
    await enviarJson('/solicitudes', { nombre, correo, empresa })
    escribirCodigo('')
    transicion(() => ir('codigo'))
  }
  const confirmar = async () => {
    fijarToken((await enviarJson<{ token: string }>('/solicitudes/confirmar', { correo, codigo })).token)
    transicion(() => ir('clave'))
  }
  const crear = async () => {
    if (nueva !== otra) throw new Error(t('Las dos claves no coinciden.'))
    alEntrar(await enviarJson<Sesion>('/clave-nueva', { token, clave: nueva }))
  }
  const volver = <button type="button" className="enlace" onClick={() => transicion(() => { ir('datos'); fijarError('') })}>{t('Empezar de nuevo')}</button>
  const aviso = error && <p className="aviso" role="alert">{error}</p>

  if (paso === 'clave') return (
    <form className="acceso" onSubmit={(e) => hacer(e, crear)}>
      <h1>{t('Elegí tu clave')}</h1>
      <p className="suave">{t('Correo confirmado: {correo}', { correo })}</p>
      <Clave etiqueta={t('Clave (mínimo 12 caracteres)')} valor={nueva} alEscribir={escribirNueva} nueva />
      <Clave etiqueta={t('Repetila')} valor={otra} alEscribir={escribirOtra} nueva />
      <button className="boton" disabled={esperando}>{t('Crear cuenta')}</button>
      {aviso}
      {volver}
    </form>
  )
  if (paso === 'codigo') return (
    <form className="acceso" onSubmit={(e) => hacer(e, confirmar)}>
      <h1>{t('Revisá tu correo')}</h1>
      <p className="suave">{t('Si {correo} puede crear una cuenta, le llegó un código de 6 dígitos. Vale 10 minutos.', { correo })}</p>
      <label>{t('Código')}<input inputMode="numeric" autoComplete="one-time-code" required pattern="[0-9]{6}" maxLength={6} value={codigo} onChange={(e) => escribirCodigo(e.target.value)} /></label>
      <button className="boton" disabled={esperando}>{t('Confirmar')}</button>
      {aviso}
      {volver}
    </form>
  )
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, pedirCodigo)}>
      <h1>{t('Crear cuenta')}</h1>
      <p className="suave">{t('Vas a administrar tu empresa. Solo vos y las cuentas que crees ven sus datos.')}</p>
      <label>{t('Tu nombre')}<input required maxLength={100} autoComplete="name" value={nombre} onChange={(e) => escribirNombre(e.target.value)} /></label>
      <label>{t('Tu correo')}<input type="email" required maxLength={256} autoComplete="email" value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
      <label>{t('Empresa')}<input required maxLength={100} autoComplete="organization" value={empresa} onChange={(e) => escribirEmpresa(e.target.value)} /></label>
      <button className="boton" disabled={esperando}>{t('Enviar código')}</button>
      {aviso}
      <p><a href="#/">{t('Ya tengo cuenta')}</a></p>
    </form>
  )
}
