# Progreso de Argos

## Estado
**Etapa 2 terminada (31/12/2026), esperando aprobación.** No empezar la 3 sin ella.

## Hecho
- Etapa 1: compose, dos bases, roles, RLS, `/salud`.
- Servicio `sincronizar`: CISA KEV, Mozilla, Debian, Ubuntu, MSRC, NVD, CVE List y EPSS. Cada 12 h;
  reintenta a los 30 min; atiende la cola cada 5 s. Primera carga: unos 9 min y cerca de 1 GB.
- Comparadores (numérico y `dpkg`), catálogo de alias, motor de estados, soporte de sistemas.
- Búsqueda de un CVE: `app.busqueda.buscar` (todavía sin endpoint; es de la etapa 3).
- 67 casos en `api/app/casos_conocidos.csv`: **65 aciertos, 0 falsos negativos, 0 falsos positivos,
  2 "no lo sé"**. 78 tests.

## Decisiones
- NVD completa rangos de 7-Zip y Reader (CVE List no alcanza: en CVE-2023-26369 solo declara Reader 20.x).
  En Chrome se ignoran los CVE que solo NVD le adjudica (incluye fallas de ChromeOS).
- Edge usa MSRC también en Linux (el CSV decía CVE List).
- Cobertura: fallas publicadas desde 2021-01-01.
- Una fuente sin éxito en 72 h no permite decir "sin fallas conocidas".
- Debian `unimportant` abierto = no afecta (criterio de Debian).
- Una corrección de Ubuntu Pro cuenta como versión que corrige: sin ella, la PC figura vulnerable.
- Firefox/Reader: cada rama se evalúa por separado; una rama ESR cerrada no se da por buena.
- Instalado en Linux sin origen (`fabricante`, `snap`, `flatpak`, `distro`) = "no lo sé".
- Dependencia nueva: `pyyaml`, porque los avisos de Mozilla vienen en YAML.
- Se usan las descargas directas de GitHub: su API sin clave permite 60 pedidos por hora.

## Pendiente y a resolver
- **7-Zip en Windows nunca sale verde:** para 5 CVE (CVE-2022-47111, -47112, CVE-2023-40481,
  CVE-2025-11001, -11002) CVE List y NVD solo dicen qué versión estaba afectada, no cuál corrige.
  Propuesta sin aprobar: leer https://www.7-zip.org/history.txt (cubre 11001/11002) y una tabla
  manual con enlaces para el resto.
- Adobe (helpx) responde 403 a pedidos automáticos: los casos de Reader salen de CERT-EU (y uno de
  Tenable), no del boletín. Conviene revisarlos a mano.
- En los casos de Debian y Ubuntu el aviso oficial es la misma fuente que carga Argos.
- El EPSS que no está en caché queda vacío. La búsqueda puntual consulta solo CVE List, no NVD.
- Etapa 3: con RLS la API no puede listar empresas sin fijar una. Decidir cómo elige empresa sin login.
  Los equipos tienen que mandar `origen` en Linux y la versión de Windows (`22H2`, `25H2`).
- Etapa 4: `docs/diseno/Argos v2.pdf` muestra cosas fuera de alcance (WinRAR, login, usuarios,
  reporte PDF, instalar script, historial, NVD y Red Hat como fuentes) y dice "Faltan datos" donde
  la especificación dice "No lo sé". Confirmar antes de construir.
- La especificación cita `docs/fuentes-vulnerabilidades.csv`; está en `docs/diseno/`.
- Los tests avisan que Starlette pide `httpx2` en lugar de `httpx`. Hoy funciona.

## Cómo seguir
1. Leer `CLAUDE.md`, este archivo y la sección de la etapa en `docs/diseno/prompt-argos.md`.
2. `docker compose up -d --build --wait` y `docker compose run --rm --build pruebas`.
3. `docker compose logs -f sincronizar` hasta `Listo epss`; después
   `docker compose exec api python -m app.medir`.

## Notas
- Puerto 5433 porque 5432 lo usa otro proyecto (tfinder).
- `argos_owner` solo migra; con RLS forzado tampoco ve filas de `argos_usuarios`.
- `argos_sync` ve la cola de todas las empresas y solo cambia `estado` y `resuelta`.
- `db/init.sh` corre solo con el volumen vacío (`docker compose down -v` borra los datos).
- Sin modelos ORM por ahora.
