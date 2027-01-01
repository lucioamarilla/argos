# Progreso de Argos

## Estado
**Fase 2 terminada (etapas 5 a 11), el 31/12/2026.** El usuario pidió seguir hasta el final sin frenar.
**Fase 3 aprobada (etapas 12 a 15 y la revisión del 31/12/2026).** Sigue el plan de producción:
`docs/diseno/plan-produccion.md`.
Cómo instalar y usar, límites y lo que falta antes de usarlo en serio: `README.md`.

## Fase 3
Plan: 12 registro con código por correo; 13 claves, códigos por correo y equipos; 14 idiomas (es, en,
pt); 15 animaciones; 16 hosting gratis (Oracle Always Free + DuckDNS + Caddy; plan B, la PC con un túnel).
Se frena al final de cada etapa.

## Fase 4: producción
Plan en `docs/diseno/plan-produccion.md` (etapas 16 a 22). Antes de arrancar, el usuario decide el modelo
de entrega, el dominio, el marco legal, las PC de prueba y el destino de las copias.

## Etapa 12: crear cuenta (aprobada)
- El usuario descartó la aprobación por una cuenta central: **no hay revisor**.
- `app/solicitudes.py`: datos → código de 6 dígitos (10 min, 5 intentos) → elegir clave (30 min) →
  empresa nueva con su administrador, ya adentro. Migraciones 0008 y 0009.
- Nunca suma a alguien a una empresa que ya existe.
- El administrador solo crea cuentas de lectura.
- `app/correo.py` usa `smtplib`. Sin configurar, no se puede crear cuentas.
- Buzón de prueba: imagen `axllent/mailpit` (perfil `correo`), solo desarrollo.
- Falta: cuenta de envío real (usuario) para que los códigos lleguen a casillas de verdad.
- Para el hosting: detrás de Caddy hay que leer la IP real, o el tope por IP es uno solo para todos.

## Etapa 13: claves, códigos y equipos (aprobada)
- Código por correo: navegador nuevo, clave olvidada, cambio de clave y de correo (`app/codigos.py`).
  Sin correo configurado no se piden. Navegador recordado 90 días en una cookie firmada.
- Botón para ver la clave. Freno de intentos en la base (`app/frenos.py`, claves resumidas).
- Renombrar y borrar equipos (solo administrador); el inventario no pisa el nombre elegido.
- Registro de actividad en «Usuarios»: la API puede agregar y leer, no modificar ni borrar.
- `frenos` tiene `empresa_id` en cero y RLS propio: se frena antes de saber la empresa.
- Las cuentas de lectura siguen con clave provisoria (los enlaces del plan se descartaron).
- 218 tests; recorrido en Chrome sin ventana en una instalación aparte. Migración 0010.
- Envío real conectado con Gmail (argossupportit@gmail.com), que además es el contacto de soporte.
  La clave está solo en `.env`; se cambia con `sh conectar-gmail.sh`.

## Etapa 14: español, inglés y portugués (aprobada; traducciones pendientes de revisión nativa)
- Selector en la entrada y en la cabecera; se guarda por cuenta (migración 0011) y en una cookie, que es
  la que lee la API para mensajes, correos y PDF. Sin librerías nuevas.
- El texto en español es la clave: `api/app/textos.py` y `web/src/textos.ts`. Un texto nuevo va con
  `tr()` o `t()`; si falta la traducción, fallan los tests (API) o no compila (web).
- Quedan en español: los scripts de inventario (y sus avisos), los nombres de columnas del CSV y el
  comando `app.cuentas`. Las descripciones de las fallas siguen en inglés. Los PDF guardados no cambian.
- Las traducciones las hice yo: no las revisó un hablante nativo.
- 457 tests; recorrido de las pantallas de administrador en los tres idiomas en una instalación aparte,
  sin errores de consola. No se recorrió la vista de solo lectura.

## Etapa 15: animaciones (aprobada; probada solo en Chrome)
- `web/src/transicion.ts`: fundido de 200 ms con View Transitions, sin librerías. Secciones, entrar y
  salir, y los pasos de registro, código, clave olvidada y revisión de carga.
- Con movimiento reducido o sin soporte del navegador, cambia como antes.
- La cabecera queda fuera de la transición: dentro, los clics en el menú se perdían durante el fundido.
- Probado en Chrome sin ventana (ancho y 390 px), también los casos sin soporte y movimiento reducido.
  Falta verlo a ojo, y no se probó en Firefox ni Safari.
- Auditoría posterior (fotos a mitad del fundido): la pantalla vieja pasaba sobre la cabecera al estar
  desplazada, se superponía con la nueva, el alto se encogía y la barra corría todo 15 px. Corregido:
  la vieja no se dibuja, la nueva aparece, sin animar tamaño ni posición, y `scrollbar-gutter: stable`.
  Para revisar animaciones hay que mirar fotogramas, no solo duraciones.

## Revisión y arreglos del 31/12/2026 (aprobada)
- Arreglado: con la API caída ya no muestra la entrada ni finge que saliste; una dirección mal formada no
  deja la página en blanco; cambiar de idioma conserva lo escrito; un `PATCH /usuarios/{id}` vacío da 422;
  `ARGOS_SECRETO` puesto en el `.env`; README al día.
- `api/app/cabeceras.py`: CSP, X-Frame-Options, nosniff y Referrer-Policy en todas las respuestas. HSTS
  queda para el proxy de la etapa 16. Un recurso externo nuevo en la web hay que sumarlo a la CSP.
- Lo leído queda en memoria (`usar`, en `web/src/api.ts`): al volver a una pantalla aparece al instante con
  «Actualizando…». Si falla, va el error y no lo viejo. Se vacía al entrar, salir y guardar algo.
- Animaciones: el contenido se funde al llegar, «Mirando…» aparece recién a los 150 ms, y desplegables,
  pestañas y campo de código entran suaves. Propuesta sin hacer: que el ojo de la PC se abra al entrar.
- Diseño: ojo en las claves, menú en el celular (cabecera de 61 px; eran unos 250), botón propio para
  elegir archivos, enlaces de la entrada más juntos y respuesta al pasar el mouse.
- Reportes PDF: logo en el encabezado (SVG dentro de la plantilla) y tablas que ya no se pasan del margen.
  Los reportes guardados antes no cambian.
- 465 tests; recorrido en Chrome sin ventana a 1440 y 390 px, también la vista de solo lectura.
  Falta Firefox, Safari, arrastrar un archivo de verdad y mirar el visor de PDF con la CSP nueva.
- Límite: si en otra pestaña entrás con otra cuenta, la primera puede mostrar un instante lo que ya
  había leído. Los avisos que ya están en pantalla no cambian de idioma.

## Ocho programas más (31/12/2026, aprobada)
- Zoom, TeamViewer, AnyDesk, LibreOffice, VLC, .NET Runtime, Java de Oracle, y Microsoft 365 y Office: 19 en total.
  Cada uno con 3 casos o más sacados a mano del aviso oficial (casos 90 a 129).
- Fuentes nuevas: notas de seguridad de Office (compilación corregida de cada canal; MSRC no la da en todos
  los meses), versiones publicadas de .NET, boletines de Zoom (CVE List dice «see references») y
  `comprobados.csv`, a mano. Ahí está AnyDesk: NVD da mal la versión corregida de CVE-2025-27916, 27917 y 27918.
- Ramas: si un aviso no nombra la rama instalada, solo se descarta si el fabricante la siguió nombrando
  después de esa fecha. Si no, «no lo sé».
- Para agregar un programa: subir `CATALOGO` en `sync.py`. Obliga a releer CVE List y NVD enteros.
- Una descarga cortada a la mitad ahora se reintenta.
- Afuera, en «no lo sé»: .NET Framework (se corrige con Windows y su versión no dice los parches), SDK de .NET,
  ASP.NET Core, otros Java (OpenJDK, Temurin), Office 2016, Visio y Project.
- Falta: confirmar con un Windows real los nombres y versiones que guarda cada programa. Salen de lo
  documentado, no de una PC. Los boletines de Zoom se leen de los últimos 20 más tres anteriores.
- 129 casos contra la base real: 125 aciertos, 0 falsos negativos, 0 falsos positivos, 4 «no lo sé» (los 3 de
  antes y AnyDesk 9.0.6, por otras fallas de AnyDesk sin versión corregida). El caso 64 usaba VLC como programa
  no reconocido; ahora usa Audacity.
- 517 tests. No se recorrieron las pantallas en el navegador después de este cambio.

## Formato de carga (aprobado)
CSV: UTF-8, `;`, una fila por programa; la empresa va en la URL (`POST /empresas/{id}/carga`,
el archivo es el cuerpo, `Content-Type: text/csv` o `application/json`).
`identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario`
JSON (un equipo): `{"identificador","equipo","grupo","sistema","version_sistema","fecha_inventario",
"programas":[{"programa","version","origen"}]}`. `fecha_inventario` es opcional.
Ampliación de las etapas 7 y 8 (opcional, sin aprobar por el usuario): columna CSV `compilacion`
(`10.0.<build>.<revisión>` de Windows) y, en JSON, `compilacion`, `kernel`, `kernel_paquete`,
`paquetes` (`[[paquete, versión]]`) y `avisos`. Sin eso los parches del sistema quedan en "no lo sé".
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

## Etapa 7: script de inventario
- `app/scripts/argos-inventario.sh` y `.ps1`, descargables desde "Cargar". No envían nada: escriben un JSON.
- El de Linux se corrió en un Ubuntu 24.04 real (1488 paquetes, 82 programas, sin avisos).
- **El de Windows no se probó** (no hay PowerShell acá): falta correrlo en una PC real y cargar el resultado.

## Etapa 8: más programas y parches del sistema
- Programas nuevos: Thunderbird, PostgreSQL, Apache HTTP Server, NGINX, WinRAR y Notepad++.
  Con los anteriores son 11. Cada uno con 3 casos o más sacados del aviso oficial.
- Sistemas (`app/sistema.py`): Windows 10, 11 y Server por número de revisión (MSRC); Ubuntu 22.04,
  24.04 y 26.04, Debian 12 y 13, y Red Hat 8, 9 y 10 por paquetes, con el orden de dpkg o rpm.
  En el kernel cuenta el que está en uso; si hay uno corregido sin usar, avisa que falta reiniciar.
- Rocky, AlmaLinux y CentOS: el script junta sus paquetes, pero **no se evalúan** ("no lo sé").
- 89 casos: 86 aciertos, 0 falsos negativos, 0 falsos positivos, 3 "no lo sé" (7-Zip 31 y 60, Firefox 69).
  Los parches del sistema no tienen casos en esa planilla: se prueban con tests (`test_sistema.py`)
  y con el inventario real; falta contrastarlos a mano contra avisos de cada distribución.
- Lo que conviene saber:
  - Una PC Ubuntu o Debian al día casi nunca sale verde: la distribución publica fallas sin corrección,
    y cuentan. El inventario real dio 7645 (2 en KEV): 1120 con actualización, 442 solo con Ubuntu Pro,
    6083 sin corrección. "Qué hacer" solo propone actualizar lo que tiene actualización.
  - Red Hat nunca sale verde: la fuente cargada solo trae lo ya corregido.
  - Office 2016, 2019 y 2021 quedan "no lo sé" avisando que terminó su soporte.
  - La base de vulnerabilidades pasó a unos 410 MB.
- Sin fuente comprobada, quedan en "no lo sé" (pendientes): MySQL, MariaDB, Tomcat, PHP, Docker,
  Teams, ScreenConnect, VNC, SQL Server, Visual C++ Redistributable, Foxit, Exchange y SharePoint.
- `python -m app.ficticios` ahora carga directo en la base y actualiza las empresas si ya existen.

## Etapa 9: historial, fuentes y primer uso
- Historial (`app/historial.py`): una foto por empresa, lo que cambió y la cuenta por día. Se saca al
  cargar y al abrir Historial si las fuentes se actualizaron después. Si nadie lo abre, no hay barra
  de esas semanas.
- "Corregido" solo si cambió lo instalado y la falla ya no está. Se distingue de: publicada nueva,
  retirada por la fuente, ya no se puede confirmar, programa quitado.
- Fuentes: para qué sirve cada una, último error y botón "Actualizar ahora" (deja un pedido en la cola;
  la sincronización baja lo que tenga más de 10 minutos). Primer uso con los tres pasos.
- Un inventario de más de 30 días ya no puede salir "sin fallas conocidas" (queda "no lo sé") y se avisa.
  La especificación pedía solo avisar; se cambió por la regla de no dar por bueno lo que no se sabe.
- Comprobado cargando dos veces una empresa de prueba con actualizaciones, un programa quitado y uno
  que volvió a una versión vieja.

## Etapa 10: login y usuarios
- Argon2id (`argon2-cffi`) y sesiones de Starlette firmadas (`itsdangerous`): cookie HttpOnly,
  SameSite=Strict, 12 h. CSRF por comprobante en cabecera. 5 fallos por correo frenan 15 minutos
  (en memoria). Salir, desactivar o cambiar la clave invalida las sesiones abiertas.
- Roles: administrador (carga, usuarios, actualizar fuentes) y lectura (mira y genera reportes).
- La API ya no lleva la empresa en la dirección: `/resumen`, `/equipos/{id}`, etc. Sale de la sesión.
- Una cuenta pertenece a una sola empresa y el correo es único en todo Argos.
- Primer administrador: `docker compose exec api python -m app.cuentas crear-admin "Empresa" correo "Nombre"`.
  Los demás se invitan desde "Usuarios", con clave provisoria que se ve una vez (no se manda correo).
- Ya no se crean empresas desde la interfaz: se crean con ese comando.
- Tests: ninguna ruta responde sin sesión, y una empresa no ve, baja ni toca nada de otra, PDF incluidos.

## Etapa 11: cierre
- Revisión de seguridad con `arquitecto`: sin cruce de datos entre empresas, inyección ni SSRF.
  Corregido: un CSV podía colgar la API (topes por empresa y agrupado lineal); cuerpo sin tope antes
  del login; freno de intentos salteable en paralelo o borrable; redirecciones a http en las descargas;
  cola de CVE sin tope; 500 con JSON raro; el script de Linux salteaba paquetes a medio configurar y
  decía "Listo" sin poder escribir; el de Windows no leía otros usuarios ni avisaba.
  Aceptado y anotado en README: bloqueo a propósito de una cuenta, saber si un correo existe en otra
  empresa, reportes sin tope. A verificar: un tar o YAML hostil de una fuente podría trabar la
  sincronización.
- Dependencias: npm sin fallas conocidas. Pillow 13.0.0 tiene un aviso sin corrección publicada (en
  `ImageMath`, que no se usa). `pip` se quitó de la imagen final.
- Instalación desde cero siguiendo el README, en un proyecto Compose aparte: unos 15 minutos de primera
  carga. Copia y restauración probadas: mismos datos, RLS forzado y el login funciona.
- 197 tests; 89 casos con 0 falsos negativos y 0 falsos positivos; 44 pantallas en 1440 y 390 px sin
  errores de consola ni desbordes, con las 4 empresas (Chrome sin ventana).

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
- En la fase 1 la especificación dejaba afuera historial, login y otros que la fase 2 agrega. Dice "No lo sé" y no "Faltan datos". Sí hay "¿Nos afecta?" y "Fuentes".
- Sin carga a mano de un equipo (el diseño la mostraba): se sube CSV o JSON.
- Sin router ni librería de componentes; rutas con `#`. Dependencias fuera de la especificación:
  `@vitejs/plugin-react` (compilar JSX) y `@fontsource/*` (fuentes servidas localmente).
- La API acepta solo `Host` local.
- Se usan las descargas directas de GitHub: su API sin clave permite 60 pedidos por hora.

## Pendiente y a resolver
- Recorrer la interfaz en un navegador real y crear tu cuenta de administrador (usuario).
- Probar `argos-inventario.ps1` en un Windows real: correrlo, cargar el JSON y comparar la lista de
  programas y la revisión (`winver`) con la PC.
- Contrastar a mano algunos parches del sistema contra los avisos de cada distribución.
- Aprobar o no la ampliación del formato de carga y la regla de los 30 días.
- `git push` (el repositorio local está adelantado respecto de `origin`).
- En `docs/diseno/sistemas-operativos.csv`, Windows Server 2022 no termina en 10/2026: esa fecha es la
  del soporte principal; el de seguridad sigue hasta el 14/10/2031.
- Un Chrome viejo muestra miles de fallas (5277 en 124.0.6367.201); se listan 20 por programa.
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
Ver `README.md`. Después de traer estos cambios: `docker compose up -d --build --wait` y crear un
administrador por empresa con `python -m app.cuentas crear-admin`.

## Notas
- Puerto 5433 porque 5432 lo usa otro proyecto (tfinder).
- `argos_owner` solo migra; con RLS forzado tampoco ve filas de `argos_usuarios`.
- `argos_sync` ve la cola de todas las empresas y solo cambia `estado` y `resuelta`.
- `db/init.sh` corre solo con el volumen vacío (`docker compose down -v` borra los datos).
- Sin modelos ORM por ahora.

## Tinta líquida en las pantallas de entrada (hecha, falta que la apruebes)
- `web/src/tinta.tsx` (adaptado de "Warp" de Paper Shaders, Apache-2.0) y `Portada` en `acceso.tsx`:
  tinta turquesa a la izquierda en entrar, crear cuenta, olvidé mi clave y elegir la clave provisoria.
  En el celular va arriba. Los formularios no cambian.
- Sin Tailwind ni shadcn (el componente original no usa ninguno). Sin dependencias nuevas.
- Probado en Chrome sin ventana: entrar, registro, olvidé (ancho) y registro a 390 px; la tinta se
  mueve, con movimiento reducido queda fija y no se recrea al cambiar de pantalla.
- Sin probar: la pantalla de clave provisoria, los pasos de código, Firefox y Safari.
