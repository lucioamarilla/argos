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
      {registro.datos?.disponible && <p><a href="#/registro">Crear una cuenta para mi empresa</a></p>}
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
      <label>Clave (mínimo 12 caracteres)<input type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={nueva} onChange={(e) => escribirNueva(e.target.value)} /></label>
      <label>Repetila<input type="password" autoComplete="new-password" required maxLength={128} value={otra} onChange={(e) => escribirOtra(e.target.value)} /></label>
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
