import { useState, type FormEvent } from 'react'
import { pedir, usar, type Sesion } from './api'
import { CampoCodigo, Clave, Logo } from './comunes'

const json = (method: string, cuerpo: object) =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })
type ConCodigo = Sesion | { codigo_requerido: true }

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
    if ('codigo_requerido' in r) pedirlo(true)
    else alEntrar(r)
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, entrar)}>
      <Logo tamano={72} />
      <h1>{pideCodigo ? 'Confirmá que sos vos' : 'Entrá a tu panel'}</h1>
      {pideCodigo ? <>
        <p className="suave">Es la primera vez desde este navegador. Mandamos un código a {correo}.</p>
        <CampoCodigo valor={codigo} alEscribir={escribirCodigo} />
      </> : <>
        <label>Correo<input type="email" autoComplete="username" required maxLength={256} value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
        <Clave etiqueta="Clave" valor={clave} alEscribir={escribirClave} />
      </>}
      <button className="boton" disabled={esperando}>Entrar</button>
      {aviso && <p className="aviso" role="alert">{aviso}</p>}
      {pideCodigo ? <button type="button" className="enlace" onClick={() => { pedirlo(false); escribirCodigo('') }}>Volver</button> : <>
        {registro.datos?.disponible && <>
          <p><a href="#/olvide">Olvidé mi contraseña</a></p>
          <p><a href="#/registro">Crear una cuenta para mi empresa</a></p>
        </>}
        <p className="suave">¿Tu empresa ya usa Argos? Pedí la cuenta a su administrador.</p>
        {registro.datos?.soporte && <p className="suave">Soporte: <a href={`mailto:${registro.datos.soporte}`}>{registro.datos.soporte}</a></p>}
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
    marcar(true)
  }
  const cambiar = async () => {
    if (nueva !== otra) throw new Error('Las dos claves no coinciden.')
    alEntrar(await pedir<Sesion>('/recuperar/confirmar', json('POST', { correo, codigo, nueva })))
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, enviado ? cambiar : mandar)}>
      <h1>{enviado ? 'Elegí una clave nueva' : 'Olvidé mi contraseña'}</h1>
      {enviado ? <>
        <p className="suave">Si {correo} tiene una cuenta, le llegó un código. Vale 10 minutos.</p>
        <CampoCodigo valor={codigo} alEscribir={escribirCodigo} />
        <Clave etiqueta="Clave nueva (mínimo 12 caracteres)" valor={nueva} alEscribir={escribirNueva} nueva />
        <Clave etiqueta="Repetila" valor={otra} alEscribir={escribirOtra} nueva />
      </> : <label>Tu correo<input type="email" required maxLength={256} autoComplete="username" value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>}
      <button className="boton" disabled={esperando}>{enviado ? 'Guardar y entrar' : 'Enviar código'}</button>
      {aviso && <p className="aviso" role="alert">{aviso}</p>}
      <p><a href="#/">Volver a la entrada</a></p>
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
    if (nueva !== otra) throw new Error('Las dos claves nuevas no coinciden.')
    const r = await pedir<ConCodigo>('/sesion/clave', json('PUT', { actual, nueva, codigo: pideCodigo ? codigo : '' }))
    if ('codigo_requerido' in r) return pedirlo(true)
    alCambiar(r)
    avisar('Clave cambiada.')
    pedirlo(false)
    escribirActual(''); escribirNueva(''); escribirOtra(''); escribirCodigo('')
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, guardar)}>
      <h1>{provisoria ? 'Elegí tu clave' : 'Cambiar mi clave'}</h1>
      {provisoria && <p className="suave">La que te dieron es provisoria.</p>}
      <Clave etiqueta="Clave actual" valor={actual} alEscribir={escribirActual} />
      <Clave etiqueta="Clave nueva (mínimo 12 caracteres)" valor={nueva} alEscribir={escribirNueva} nueva />
      <Clave etiqueta="Repetila" valor={otra} alEscribir={escribirOtra} nueva />
      {pideCodigo && <CampoCodigo valor={codigo} alEscribir={escribirCodigo} />}
      <button className="boton" disabled={esperando}>{pideCodigo ? 'Confirmar' : 'Guardar'}</button>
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
    avisar('Correo cambiado.')
    pedirlo(false)
    escribirCorreo(''); escribirClave(''); escribirCodigo('')
  }
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, guardar)}>
      <h2>Cambiar mi correo</h2>
      <p className="suave">Hoy entrás con {actual}.</p>
      {pideCodigo ? <CampoCodigo valor={codigo} alEscribir={escribirCodigo} /> : <>
        <label>Correo nuevo<input type="email" required maxLength={256} value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
        <Clave etiqueta="Tu clave" valor={clave} alEscribir={escribirClave} />
      </>}
      <button className="boton" disabled={esperando}>{pideCodigo ? 'Confirmar' : 'Enviar código al correo nuevo'}</button>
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
    ir('codigo')
  }
  const confirmar = async () => {
    fijarToken((await enviarJson<{ token: string }>('/solicitudes/confirmar', { correo, codigo })).token)
    ir('clave')
  }
  const crear = async () => {
    if (nueva !== otra) throw new Error('Las dos claves no coinciden.')
    alEntrar(await enviarJson<Sesion>('/clave-nueva', { token, clave: nueva }))
  }
  const volver = <button type="button" className="enlace" onClick={() => { ir('datos'); fijarError('') }}>Empezar de nuevo</button>
  const aviso = error && <p className="aviso" role="alert">{error}</p>

  if (paso === 'clave') return (
    <form className="acceso" onSubmit={(e) => hacer(e, crear)}>
      <h1>Elegí tu clave</h1>
      <p className="suave">Correo confirmado: {correo}</p>
      <Clave etiqueta="Clave (mínimo 12 caracteres)" valor={nueva} alEscribir={escribirNueva} nueva />
      <Clave etiqueta="Repetila" valor={otra} alEscribir={escribirOtra} nueva />
      <button className="boton" disabled={esperando}>Crear cuenta</button>
      {aviso}
      {volver}
    </form>
  )
  if (paso === 'codigo') return (
    <form className="acceso" onSubmit={(e) => hacer(e, confirmar)}>
      <h1>Revisá tu correo</h1>
      <p className="suave">Si {correo} puede crear una cuenta, le llegó un código de 6 dígitos. Vale 10 minutos.</p>
      <label>Código<input inputMode="numeric" autoComplete="one-time-code" required pattern="[0-9]{6}" maxLength={6} value={codigo} onChange={(e) => escribirCodigo(e.target.value)} /></label>
      <button className="boton" disabled={esperando}>Confirmar</button>
      {aviso}
      {volver}
    </form>
  )
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, pedirCodigo)}>
      <h1>Crear cuenta</h1>
      <p className="suave">Vas a administrar tu empresa. Solo vos y las cuentas que crees ven sus datos.</p>
      <label>Tu nombre<input required maxLength={100} autoComplete="name" value={nombre} onChange={(e) => escribirNombre(e.target.value)} /></label>
      <label>Tu correo<input type="email" required maxLength={256} autoComplete="email" value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
      <label>Empresa<input required maxLength={100} autoComplete="organization" value={empresa} onChange={(e) => escribirEmpresa(e.target.value)} /></label>
      <button className="boton" disabled={esperando}>Enviar código</button>
      {aviso}
      <p><a href="#/">Ya tengo cuenta</a></p>
    </form>
  )
}
