import { useState, type FormEvent } from 'react'
import { pedir, type Sesion } from './api'
import { Logo } from './comunes'

export function Entrar({ alEntrar }: { alEntrar: (s: Sesion) => void }) {
  const [correo, escribirCorreo] = useState('')
  const [clave, escribirClave] = useState('')
  const [error, fijarError] = useState('')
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
      <p className="suave">¿Sin cuenta o sin clave? Pedíselas a un administrador de tu empresa.</p>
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
