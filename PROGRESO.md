# Progreso de Argos

## Estado
**Fase 2 en curso. El usuario pidió (31/12/2026) seguir hasta el final sin frenar entre etapas.**
Fase 2: `docs/diseno/prompt-argos-fase2.md`. Etapas 5 y 6 hechas.

## Formato de carga (aprobado)
CSV: UTF-8, `;`, una fila por programa; la empresa va en la URL (`POST /empresas/{id}/carga`,
el archivo es el cuerpo, `Content-Type: text/csv` o `application/json`).
`identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario`
JSON (un equipo): `{"identificador","equipo","grupo","sistema","version_sistema","fecha_inventario",
"programas":[{"programa","version","origen"}]}`. `fecha_inventario` es opcional.
Repetir un equipo reemplaza su lista. Un equipo con error se rechaza entero. Una fila que no se puede
atribuir (columnas de más o de menos) rechaza el archivo. Límite: 5 MB y 20.000 filas.

## Hecho
- Etapa 1: compose, dos bases, roles, RLS, `/salud`.
- Servicio `sincronizar`: CISA KEV, Mozilla, Debian, Ubuntu, MSRC, NVD, CVE List y EPSS. Cada 12 h;
  reintenta a los 30 min; atiende la cola cada 5 s. Primera carga: unos 9 min y cerca de 1 GB.
- Comparadores (numérico y `dpkg`), catálogo de alias, motor de estados, soporte de sistemas.
- Búsqueda de un CVE: `app.busqueda.buscar`.
- Etapa 3 (parcial): `GET /empresas/{id}/` + `programas/{id}`, `equipos/{id}`, `grupos/{id}`, `cve/{cve}`
  (`app/consultas.py`). "¿Nos afecta?" solo dice "no" si se descartó en todos los programas de todas las
  PC; un programa no reconocido o una PC sin programas lo deja en "no lo sé". 87 tests.
- Etapa 3: `POST/GET /empresas` (listado con política RLS solo de lectura sobre `empresas`), carga,
  `GET /empresas/{id}/grupos` y datos ficticios: `docker compose exec api python -m app.ficticios`.
  Grupo de 100 PC: 1,0 s (mediana); búsqueda de un CVE: 1,2 s (con caché en `versiones.numerica`).
- Corregido un falso negativo de la etapa 2: una distro sin soporte, o un paquete de Ubuntu sin avisos
  hace más de un año, ya no puede salir "sin fallas conocidas".
- 69 casos: 66 aciertos, 0 falsos negativos, 0 falsos positivos, 3 "no lo sé". 113 tests.
- Etapa 4: React, Vite y TypeScript en `web/`, compilado dentro de la imagen de la API. Inicio, grupos,
  grupo (por equipo y por programa), PC, carga con revisión (`?revisar=true`), "¿Nos afecta?" y fuentes.
  Recorrido con las 4 empresas en 1440×900 y 390×844 en Chrome sin ventana: sin errores de consola ni
  desbordes. La extensión de Chrome no estaba conectada, así que nadie lo revisó en un navegador real.

## Etapa 5: revisión
- Todo lo de la fase 1 cumple, salvo lo anotado abajo. 117 tests; 69 casos: 66 aciertos, 0 FN, 0 FP, 3 "no lo sé".
- Corregidos: (1) un paquete de distro sin ningún aviso (`firefox` en Debian, `firefox-esr` en Ubuntu)
  salía "sin fallas conocidas"; (2) "¿Nos afecta?" descartaba Edge ante un CVE de Chrome sobre el que
  Microsoft no dijo nada; (3) la matriz del grupo decía "equipos con fallas: 0" sin aclarar "conocidas".
- Comprobado desde cero en un proyecto Compose aparte: sin datos de fuentes, los 190 equipos quedan
  en "no lo sé".
- Incompleto: las fallas de Debian no traen fecha de publicación ("sin dato").
- Recorrido en Chrome sin ventana (25 pantallas, 1440 y 390 px): sin errores ni desbordes.
  La extensión de Chrome no estaba conectada: falta que el usuario lo mire en su navegador.
- Las capturas de las pantallas nuevas parecen estar en `docs/diseno/Argos v2.pdf` (revisar por etapa).

## Etapa 6: detalle de falla y reportes
- "¿Nos afecta?" es también el detalle: qué es, qué podría pasar, qué versión corrige, equipos, fuentes y fechas.
- `detalles` (descripción, CWE, CVSS) sale de CVE List; KEV suma ransomware. Frases fijas en `app/consecuencias.py`.
- Tres reportes PDF (`app/reportes.py`, plantilla en `app/plantillas/`), guardados en `reportes` con RLS.
- Dependencias nuevas: `weasyprint` (la pide la especificación) y `jinja2` (plantilla con escape automático).
- Comprobado con la empresa de 100 PC: números iguales a la pantalla, páginas revisadas como imagen.
- "Peligros" lista todas las de KEV y las 30 siguientes, no las 7.000: dice cuántas quedan afuera.
- Sin "Marcar como corregida" (está en el diseño): pondría en verde una PC sin inventario que lo pruebe.
- Las descripciones de las fallas quedan en inglés: no se usa modelo de lenguaje.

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
- La especificación manda sobre los diseños: sin login, usuarios, historial, reporte PDF, script,
  WinRAR ni Red Hat; dice "No lo sé" y no "Faltan datos". Sí hay "¿Nos afecta?" y "Fuentes".
- Sin carga a mano de un equipo (el diseño la mostraba): se sube CSV o JSON.
- Sin router ni librería de componentes; rutas con `#`. Dependencias fuera de la especificación:
  `@vitejs/plugin-react` (compilar JSX) y `@fontsource/*` (fuentes servidas localmente).
- La API acepta solo `Host` local (no hay login).
- Se usan las descargas directas de GitHub: su API sin clave permite 60 pedidos por hora.

## Pendiente y a resolver
- Recorrer la interfaz en un navegador real (usuario).
- `git push` (el repositorio local está adelantado respecto de `origin`).
- Un Chrome viejo muestra miles de fallas (5277 en 124.0.6367.201); se listan 20 por programa.
- Un inventario viejo se muestra con su fecha, pero no cambia el estado.
- **7-Zip en Windows nunca sale verde:** para 5 CVE (CVE-2022-47111, -47112, CVE-2023-40481,
  CVE-2025-11001, -11002) CVE List y NVD solo dicen qué versión estaba afectada, no cuál corrige.
  Propuesta sin aprobar: leer https://www.7-zip.org/history.txt (cubre 11001/11002) y una tabla
  manual con enlaces para el resto.
- Adobe (helpx) responde 403 a pedidos automáticos: los casos de Reader salen de CERT-EU (y uno de
  Tenable), no del boletín. Conviene revisarlos a mano.
- En los casos de Debian y Ubuntu el aviso oficial es la misma fuente que carga Argos.
- El EPSS que no está en caché queda vacío. La búsqueda puntual consulta solo CVE List, no NVD.
- La especificación cita `docs/fuentes-vulnerabilidades.csv`; está en `docs/diseno/`.
- Los tests avisan que Starlette pide `httpx2` en lugar de `httpx`. Hoy funciona.

## Cómo seguir
1. `docker compose up -d --build --wait`
2. `docker compose logs -f sincronizar` hasta `Listo epss` (solo la primera vez).
3. `docker compose exec api python -m app.ficticios` y abrir http://127.0.0.1:8000.
4. `docker compose run --rm --build pruebas` y `docker compose exec api python -m app.medir`.

## Notas
- Puerto 5433 porque 5432 lo usa otro proyecto (tfinder).
- `argos_owner` solo migra; con RLS forzado tampoco ve filas de `argos_usuarios`.
- `argos_sync` ve la cola de todas las empresas y solo cambia `estado` y `resuelta`.
- `db/init.sh` corre solo con el volumen vacío (`docker compose down -v` borra los datos).
- Sin modelos ORM por ahora.
