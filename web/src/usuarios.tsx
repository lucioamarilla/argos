import { useState, type FormEvent } from 'react'
import { pedir, usar, type Cuenta, type Rol } from './api'
import { Carga } from './comunes'

const ROLES: Record<Rol, string> = { administrador: 'Administrador', lectura: 'Solo lectura' }
const json = (method: string, cuerpo: object) =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })

export function Usuarios() {
  const [vuelta, recargar] = useState(0)
  const [invitando, mostrar] = useState(false)
  const [nombre, escribirNombre] = useState('')
  const [correo, escribirCorreo] = useState('')
  const [rol, elegirRol] = useState<Rol>('lectura')
  const [error, fijarError] = useState('')
  const [provisoria, fijarProvisoria] = useState<{ correo: string; clave: string }>()
  const lista = usar<Cuenta[]>(`/usuarios?v=${vuelta}`)

  async function hacer(pedido: () => Promise<void>) {
    try {
      fijarError('')
      await pedido()
      recargar((v) => v + 1)
    } catch (problema) {
      fijarError((problema as Error).message)
    }
  }
  function invitar(e: FormEvent) {
    e.preventDefault()
    void hacer(async () => {
      const r = await pedir<{ clave_provisoria: string }>('/usuarios', json('POST', { nombre, correo, rol }))
      fijarProvisoria({ correo, clave: r.clave_provisoria })
      escribirNombre(''); escribirCorreo(''); mostrar(false)
    })
  }
  const cambiar = (c: Cuenta, cambio: object) => hacer(async () => {
    const r = await pedir<{ clave_provisoria: string | null }>(`/usuarios/${c.cuenta_id}`, json('PATCH', cambio))
    fijarProvisoria(r.clave_provisoria ? { correo: c.correo, clave: r.clave_provisoria } : undefined)
  })

  return (
    <>
      <div className="fila-reporte">
        <h1>Quién puede ver esto</h1>
        <button className="boton" onClick={() => mostrar(!invitando)}>Invitar usuario</button>
      </div>
      {invitando && (
        <form className="buscador" onSubmit={invitar}>
          <input required maxLength={100} placeholder="Nombre" aria-label="Nombre" value={nombre} onChange={(e) => escribirNombre(e.target.value)} />
          <input type="email" required maxLength={256} placeholder="Correo" aria-label="Correo" value={correo} onChange={(e) => escribirCorreo(e.target.value)} />
          <select aria-label="Rol" value={rol} onChange={(e) => elegirRol(e.target.value as Rol)}>
            {Object.entries(ROLES).map(([v, texto]) => <option key={v} value={v}>{texto}</option>)}
          </select>
          <button className="boton">Crear cuenta</button>
        </form>
      )}
      {provisoria && (
        <p className="aviso" role="status">Clave provisoria de {provisoria.correo}: <code>{provisoria.clave}</code>. Se muestra una sola vez y Argos no manda correos: pasásela vos. Al entrar va a tener que cambiarla.</p>
      )}
      {error && <p className="aviso" role="alert">{error}</p>}
      <Carga de={lista}>{(cuentas) => (
        <div className="desliza"><table>
          <thead><tr><th>Nombre</th><th>Correo</th><th>Rol</th><th>Último acceso</th><th></th></tr></thead>
          <tbody>{cuentas.map((c) => (
            <tr key={c.cuenta_id}>
              <td><strong>{c.nombre}</strong>{!c.activa && <small className="suave"> (desactivada)</small>}{c.soy_yo && <small className="suave"> (vos)</small>}</td>
              <td className="mono">{c.correo}</td>
              <td>{c.soy_yo ? ROLES[c.rol] : (
                <select aria-label={`Rol de ${c.nombre}`} value={c.rol} onChange={(e) => cambiar(c, { rol: e.target.value })}>
                  {Object.entries(ROLES).map(([v, texto]) => <option key={v} value={v}>{texto}</option>)}
                </select>
              )}</td>
              <td className="mono">{c.ultimo_acceso ? new Date(c.ultimo_acceso).toLocaleString('es-AR', { hourCycle: 'h23' }) : 'nunca'}</td>
              <td>{!c.soy_yo && <>
                <button className="enlace" onClick={() => cambiar(c, { restablecer: true })}>Restablecer clave</button>{' '}
                <button className="enlace" onClick={() => cambiar(c, { activa: !c.activa })}>{c.activa ? 'Desactivar' : 'Reactivar'}</button>
              </>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}</Carga>
    </>
  )
}
