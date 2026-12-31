import { useState, type FormEvent } from 'react'
import { pedir, usar, type Cuenta, type Rol } from './api'
import { Carga } from './comunes'
import { locale, t, type Clave } from './idioma'

const ROLES: Record<Rol, Clave> = { administrador: 'Administrador', lectura: 'Solo lectura' }
const json = (method: string, cuerpo: object) =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })

type Actividad = { momento: string; quien: string; accion: string; detalle: string }

function Registro({ vuelta }: { vuelta: number }) {
  const lista = usar<Actividad[]>(`/actividad?v=${vuelta}`)
  return (
    <>
      <h2>{t('Quién hizo qué')}</h2>
      <Carga de={lista}>{(filas) => filas.length === 0 ? <p className="suave">{t('Todavía no hay nada anotado.')}</p> : (
        <div className="desliza"><table>
          <thead><tr><th>{t('Cuándo')}</th><th>{t('Quién')}</th><th>{t('Qué')}</th><th>{t('Detalle')}</th></tr></thead>
          <tbody>{filas.map((a, i) => (
            <tr key={i}>
              <td className="mono">{new Date(a.momento).toLocaleString(locale(), { hourCycle: 'h23' })}</td>
              <td className="mono">{a.quien}</td><td>{a.accion}</td><td>{a.detalle}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}</Carga>
    </>
  )
}

export function Usuarios() {
  const [vuelta, recargar] = useState(0)
  const [invitando, mostrar] = useState(false)
  const [nombre, escribirNombre] = useState('')
  const [correo, escribirCorreo] = useState('')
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
      const r = await pedir<{ clave_provisoria: string }>('/usuarios', json('POST', { nombre, correo }))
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
        <h1>{t('Quién puede ver esto')}</h1>
        <button className="boton" onClick={() => mostrar(!invitando)}>{t('Crear usuario de solo lectura')}</button>
      </div>
      {invitando && (
        <form className="buscador" onSubmit={invitar}>
          <input required maxLength={100} placeholder={t('Nombre')} aria-label={t('Nombre')} value={nombre} onChange={(e) => escribirNombre(e.target.value)} />
          <input type="email" required maxLength={256} placeholder={t('Correo')} aria-label={t('Correo')} value={correo} onChange={(e) => escribirCorreo(e.target.value)} />
          <button className="boton">{t('Crear cuenta')}</button>
        </form>
      )}
      {provisoria && (
        <p className="aviso" role="status">{t('Clave provisoria de {correo}:', { correo: provisoria.correo })} <code>{provisoria.clave}</code>. {t('Se muestra una sola vez y no se manda por correo: pasásela vos. Al entrar va a tener que cambiarla.')}</p>
      )}
      {error && <p className="aviso" role="alert">{error}</p>}
      <Carga de={lista}>{(cuentas) => (
        <div className="desliza"><table>
          <thead><tr><th>{t('Nombre')}</th><th>{t('Correo')}</th><th>{t('Rol')}</th><th>{t('Último acceso')}</th><th></th></tr></thead>
          <tbody>{cuentas.map((c) => (
            <tr key={c.cuenta_id}>
              <td><strong>{c.nombre}</strong>{!c.activa && <small className="suave"> ({t('desactivada')})</small>}{c.soy_yo && <small className="suave"> ({t('vos')})</small>}</td>
              <td className="mono">{c.correo}</td>
              <td>{t(ROLES[c.rol])}</td>
              <td className="mono">{c.ultimo_acceso ? new Date(c.ultimo_acceso).toLocaleString(locale(), { hourCycle: 'h23' }) : t('nunca')}</td>
              <td>{!c.soy_yo && c.rol === 'lectura' && <>
                <button className="enlace" onClick={() => cambiar(c, { restablecer: true })}>{t('Restablecer clave')}</button>{' '}
                <button className="enlace" onClick={() => cambiar(c, { activa: !c.activa })}>{c.activa ? t('Desactivar') : t('Reactivar')}</button>
              </>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}</Carga>
      <Registro vuelta={vuelta} />
    </>
  )
}
