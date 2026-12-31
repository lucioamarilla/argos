import { Logo } from './comunes'

export function PrimerUso({ puedeCargar }: { puedeCargar: boolean }) {
  const cargar = '#/cargar'
  // Solo lectura: no hay nada que cargar, así que no se le ofrecen los pasos.
  if (!puedeCargar) return (
    <>
      <Logo tamano={88} />
      <h1>Argos todavía no ve ningún equipo.</h1>
      <p className="suave">Cuando el administrador de tu empresa cargue los equipos, vas a ver acá qué actualizar primero.</p>
    </>
  )
  return (
    <>
      <Logo tamano={88} />
      <h1>Argos todavía no ve ningún equipo.</h1>
      <p className="suave">En tres pasos vas a saber qué actualizar primero.</p>
      <ol className="pasos">
        <li><h3>Juntá el inventario</h3><p className="suave">Corré el script en cada PC (no envía nada: deja un archivo) o armá un CSV.</p></li>
        <li><h3>Cargalo</h3><p className="suave">Podés subir varios archivos juntos y revisarlos antes de guardar. Los grupos salen de ahí.</p></li>
        <li><h3>Mirá el inicio</h3><p className="suave">Argos ordena lo urgente arriba y dice de qué equipos no lo sabe.</p></li>
      </ol>
      <p><a className="boton" href={cargar}>Cargar mi primer grupo</a> <a href={cargar}>Descargar el script</a></p>
    </>
  )
}
