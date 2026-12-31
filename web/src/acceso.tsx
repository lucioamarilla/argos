import { useState, type FormEvent } from 'react'
import { pedir, usar, type Sesion } from './api'
import { Logo } from './comunes'

export function Entrar({ alEntrar }: { alEntrar: (s: Sesion) => void }) {
  const [correo, escribirCorreo] = useState('')
  const [clave, escribirClave] = useState('')
  const [error, fijarError] = useState('')
  const registro = usar<{ disponible: boolean }>('/registro')
  async function enviar(e: FormEvent) {
    e.preventDefault()
    try {
      alEntrar(await pedir<Sesion>('/sesion', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ correo, clave }),
      }))
    } catch (problema) {
      fijarError((problema as Error).message)
    }
  }
  return (
    <form className="acceso" onSubmit={enviar}>
      <Logo tamano={72} />
      <h1>Entrá a tu panel</h1>
      <label>Correo<input type="email" autoComplete="username" required maxLength={256} value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
      <label>Clave<input type="password" autoComplete="current-password" required maxLength={128} value={clave} onChange={(e) => escribirClave(e.target.value)} /></label>
      <button className="boton">Entrar</button>
      {error && <p className="aviso" role="alert">{error}</p>}
      {registro.datos?.disponible && <p><a href="#/solicitar">Solicitar acceso para mi empresa</a></p>}
      <p className="suave">¿Tu empresa ya usa Argos? Pedí la cuenta o la clave a su administrador.</p>
    </form>
  )
}

export function CambiarClave({ provisoria, alCambiar }: { provisoria: boolean; alCambiar: (s: Sesion) => void }) {
  const [actual, escribirActual] = useState('')
  const [nueva, escribirNueva] = useState('')
  const [otra, escribirOtra] = useState('')
  const [aviso, avisar] = useState('')
  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (nueva !== otra) return avisar('Las dos claves nuevas no coinciden.')
    try {
      alCambiar(await pedir<Sesion>('/sesion/clave', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ actual, nueva }),
      }))
      avisar('Clave cambiada.')
      escribirActual(''); escribirNueva(''); escribirOtra('')
    } catch (problema) {
      avisar((problema as Error).message)
    }
  }
  return (
    <form className="acceso" onSubmit={enviar}>
      <h1>{provisoria ? 'Elegí tu clave' : 'Cambiar mi clave'}</h1>
      {provisoria && <p className="suave">La que te dieron es provisoria.</p>}
      <label>Clave actual<input type="password" autoComplete="current-password" required maxLength={128} value={actual} onChange={(e) => escribirActual(e.target.value)} /></label>
      <label>Clave nueva (mínimo 12 caracteres)<input type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={nueva} onChange={(e) => escribirNueva(e.target.value)} /></label>
      <label>Repetila<input type="password" autoComplete="new-password" required maxLength={128} value={otra} onChange={(e) => escribirOtra(e.target.value)} /></label>
      <button className="boton">Guardar</button>
      {aviso && <p className="aviso" role="status">{aviso}</p>}
    </form>
  )
}

const enviarJson = (ruta: string, cuerpo: object) =>
  pedir(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })

export function Solicitar() {
  const [nombre, escribirNombre] = useState('')
  const [correo, escribirCorreo] = useState('')
  const [empresa, escribirEmpresa] = useState('')
  const [codigo, escribirCodigo] = useState('')
  const [paso, ir] = useState<'datos' | 'codigo' | 'listo'>('datos')
  const [error, fijarError] = useState('')
  const [esperando, esperar] = useState(false)

  async function hacer(e: FormEvent, ruta: string, cuerpo: object, siguiente: 'codigo' | 'listo') {
    e.preventDefault()
    esperar(true)
    fijarError('')
    try {
      await enviarJson(ruta, cuerpo)
      ir(siguiente)
    } catch (problema) {
      fijarError((problema as Error).message)
    } finally {
      esperar(false)
    }
  }
  const aviso = error && <p className="aviso" role="alert">{error}</p>

  if (paso === 'listo') return (
    <div className="acceso">
      <h1>Solicitud enviada</h1>
      <p>La va a revisar una persona. Si la aprueba, te llega un correo para elegir tu clave.</p>
      <p><a href="#/">Volver a la entrada</a></p>
    </div>
  )
  if (paso === 'codigo') return (
    <form className="acceso" onSubmit={(e) => hacer(e, '/solicitudes/confirmar', { correo, codigo }, 'listo')}>
      <h1>Revisá tu correo</h1>
      <p className="suave">Si {correo} puede pedir acceso, le llegó un código de 6 dígitos. Vale 10 minutos.</p>
      <label>Código<input inputMode="numeric" autoComplete="one-time-code" required pattern="[0-9]{6}" maxLength={6} value={codigo} onChange={(e) => escribirCodigo(e.target.value)} /></label>
      <button className="boton" disabled={esperando}>Confirmar</button>
      {aviso}
      <button type="button" className="enlace" onClick={() => { ir('datos'); fijarError('') }}>Pedir otro código</button>
    </form>
  )
  return (
    <form className="acceso" onSubmit={(e) => hacer(e, '/solicitudes', { nombre, correo, empresa }, 'codigo')}>
      <h1>Solicitar acceso</h1>
      <p className="suave">Vas a ser administrador de tu empresa. No se crea ninguna cuenta hasta que se apruebe.</p>
      <label>Tu nombre<input required maxLength={100} autoComplete="name" value={nombre} onChange={(e) => escribirNombre(e.target.value)} /></label>
      <label>Tu correo<input type="email" required maxLength={256} autoComplete="email" value={correo} onChange={(e) => escribirCorreo(e.target.value)} /></label>
      <label>Empresa<input required maxLength={100} autoComplete="organization" value={empresa} onChange={(e) => escribirEmpresa(e.target.value)} /></label>
      <button className="boton" disabled={esperando}>Enviar</button>
      {aviso}
      <p><a href="#/">Ya tengo cuenta</a></p>
    </form>
  )
}

export function ClaveNueva({ token }: { token: string }) {
  const [nueva, escribirNueva] = useState('')
  const [otra, escribirOtra] = useState('')
  const [error, fijarError] = useState('')
  const [listo, terminar] = useState(false)
  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (nueva !== otra) return fijarError('Las dos claves no coinciden.')
    try {
      await enviarJson('/clave-nueva', { token, clave: nueva })
      terminar(true)
      dispatchEvent(new Event('sin-sesion'))
    } catch (problema) {
      fijarError((problema as Error).message)
    }
  }
  if (listo) return (
    <div className="acceso">
      <h1>Clave guardada</h1>
      <p><a href="#/">Entrar con tu correo y tu clave</a></p>
    </div>
  )
  return (
    <form className="acceso" onSubmit={enviar}>
      <h1>Elegí tu clave</h1>
      <label>Clave (mínimo 12 caracteres)<input type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={nueva} onChange={(e) => escribirNueva(e.target.value)} /></label>
      <label>Repetila<input type="password" autoComplete="new-password" required maxLength={128} value={otra} onChange={(e) => escribirOtra(e.target.value)} /></label>
      <button className="boton">Guardar</button>
      {error && <p className="aviso" role="alert">{error}</p>}
    </form>
  )
}
