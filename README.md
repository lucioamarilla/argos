<div align="center">

<img src="assets/logo.svg" alt="Argos" width="280">

**¿Esta falla nos afecta?**

Cargás el inventario de software de las PC de una empresa y Argos dice qué actualizar primero.
Si no puede saberlo, dice **«no lo sé»**. Nunca lo da por bueno.

![Hecho con Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Hecho con React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

</div>

> [!WARNING]
> Es una versión para correr en una sola máquina. **No está lista para publicarse en internet ni para
> cargar datos de empresas reales.** Antes leé [Límites](#límites) y [Antes de usarlo en serio](#antes-de-usarlo-en-serio).

## Índice

- [Qué hace](#qué-hace)
- [Cómo funciona](#cómo-funciona)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Uso](#uso)
- [Idiomas](#idiomas)
- [Formato CSV](#formato-csv)
- [Qué evalúa](#qué-evalúa)
- [Copia y restauración de la base](#copia-y-restauración-de-la-base)
- [Desarrollo](#desarrollo)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Límites](#límites)
- [Antes de usarlo en serio](#antes-de-usarlo-en-serio)

## Qué hace

- **Une dos cosas:** las fallas publicadas por las fuentes oficiales (CISA KEV, NVD, CVE List, EPSS,
  MSRC, Mozilla, Debian, Ubuntu y Red Hat OSV) y el inventario de cada PC de la empresa.
- **Responde por CVE:** para una falla concreta, dice qué equipos y programas le dan.
- **Ordena el trabajo:** la pantalla de inicio muestra qué hacer primero, por grupo y por equipo.
- **Es honesto con lo que no sabe:** un dato faltante, un programa no reconocido o una fuente caída
  quedan como «no lo sé», nunca como «no encontrado» ni como «bien».
- **En tres idiomas:** español, inglés y portugués, a elección de cada cuenta.
- **Varias empresas, un solo lugar:** cada empresa ve solo sus datos. Los usuarios tienen rol de
  administrador o de solo lectura.

## Cómo funciona

```mermaid
flowchart LR
    F[Fuentes oficiales] -->|cada 12 h| S[sincronizar]
    S --> V[(argos_vulnerabilidades<br/>solo lectura para la API)]
    I[Script de inventario<br/>Linux / Windows] -->|archivo CSV o JSON| C[Carga en la interfaz]
    C --> U[(argos_usuarios<br/>una política por empresa)]
    V --> A[API FastAPI]
    U --> A
    A --> W[Interfaz React]
```

Los scripts de inventario no envían nada por la red: escriben un archivo que vos subís a mano.

## Requisitos

- Docker con Compose.
- Unos 3 GB de disco y conexión a internet (la primera sincronización baja cerca de 1 GB).
- El stack se probó solo en Linux. El script de Windows se corre en la PC que se inventaría.

## Instalación

```sh
cp .env.example .env
```

Editá `.env`: poné cuatro claves propias (solo letras y números) y un `ARGOS_SECRETO` largo.
`openssl rand -hex 24` genera una clave y `openssl rand -hex 32` el `ARGOS_SECRETO`. Sin este último,
cada reinicio cierra las sesiones y olvida los navegadores. Las claves de la base se fijan la primera vez: cambiarlas después
en `.env` no las cambia en la base.

```sh
docker compose up -d --build --wait
docker compose logs -f sincronizar      # esperar "Listo epss" (la primera vez, unos 15 minutos)
```

Creá la primera cuenta. Pide la clave dos veces (12 caracteres o más) y crea la empresa si no existe:

```sh
docker compose exec api python -m app.cuentas crear-admin "Mi empresa" yo@ejemplo.com "Mi nombre"
```

Abrí <http://127.0.0.1:8000> y entrá.

> [!TIP]
> Para probar con datos inventados, `docker compose exec api python -m app.ficticios` carga cuatro
> empresas (10, 30, 50 y 100 PC). Para verlas, creá un administrador de cada una con el comando de
> arriba, usando su nombre exacto y un correo distinto por empresa, por ejemplo
> `"Cooperativa Los Ceibos (ficticia)"`.

## Uso

1. **Juntar el inventario.** En «Cargar equipos» se descargan los scripts.
   - Linux: `sh argos-inventario.sh -g "Ventas" -o pc.json`
   - Windows (PowerShell): `powershell -ExecutionPolicy Bypass -File argos-inventario.ps1 -Grupo "Ventas" -Salida pc.json`
     > El script de Windows todavía **no se probó en un Windows real**.
2. **Cargarlo.** Se pueden subir varios archivos juntos, JSON o CSV, y revisarlos antes de guardar.
3. **Mirarlo.** Inicio (qué hacer primero), Grupos, cada PC, «¿Nos afecta?» con un número CVE,
   Historial, Reportes en PDF y Fuentes.

Cada usuario pertenece a una empresa. Su administrador carga equipos y crea usuarios de «solo
lectura», que miran y generan reportes. No puede crear otros administradores. La clave provisoria de un invitado no se manda por correo: se ve
una sola vez en pantalla. Si alguien no puede entrar:

```sh
docker compose exec api python -m app.cuentas cambiar-clave yo@ejemplo.com
```

## Crear cuenta

Desde la entrada, cualquiera puede crear la cuenta de su empresa: pide un código a su correo, lo
confirma y elige la clave ahí mismo. No interviene nadie más. Queda como administrador de una empresa
nueva; no puede sumarse a una que ya existe.

Para activarlo completá en `.env` las variables de correo (ver `.env.example`).

Para probarlo sin mandar correos reales, en `.env` poné `ARGOS_SMTP_HOST=correo`,
`ARGOS_SMTP_PUERTO=1025`, `ARGOS_SMTP_SEGURIDAD=no` y una dirección cualquiera en
`ARGOS_CORREO_ORIGEN`. Después:

```sh
docker compose --profile correo up -d --wait
```

Los correos se ven en <http://127.0.0.1:8025>.

## Claves y códigos

Con el correo configurado, Argos pide un código de 6 dígitos (10 minutos, un solo uso) al entrar desde
un navegador nuevo, al recuperar o cambiar la clave y al cambiar el correo. Sin correo configurado no
pide códigos, y «Olvidé mi contraseña» y el cambio de correo no están disponibles.

Es un código por navegador nuevo, no un segundo factor completo: los navegadores recordados no lo piden.

El navegador queda recordado 90 días. Sin `ARGOS_SECRETO` en `.env`, cada reinicio lo olvida.

El administrador puede renombrar y borrar equipos, y en «Usuarios» ve quién hizo qué.

Para enviar con Gmail, `sh conectar-gmail.sh` pide una contraseña de aplicación, la guarda en `.env`
(que no se sube a Git) y manda un correo de prueba.

## Idiomas

Se elige en la entrada o en la cabecera (ES, EN, PT) y queda guardado en la cuenta. Cambia la interfaz,
los mensajes, los correos y los reportes que se generen desde ese momento. Las descripciones de las
fallas vienen en inglés de la fuente, y los scripts de inventario están en español.

## Formato CSV

UTF-8, separado por `;`, una fila por programa instalado:

```csv
identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario;compilacion
pc-001;ADM-01;Administración;windows 11;25H2;Google Chrome;141.0.7390.55;;2026-10-01;10.0.26200.6725
```

`fecha_inventario` y `compilacion` son opcionales. Sin `compilacion` (la revisión de Windows) los
parches del sistema quedan en «no lo sé». En Linux, `origen` dice cómo se instaló el programa:
`distro`, `fabricante`, `snap` o `flatpak`.

| Límite | Valor |
|---|---|
| Tamaño de cada archivo | 5 MB |
| Filas por archivo | 20.000 |
| Equipos por empresa | 2.000 |
| Versiones distintas de un mismo programa o paquete | 100 |

## Qué evalúa

**Programas (19):** Google Chrome, Microsoft Edge, Firefox, Thunderbird, 7-Zip, Adobe Acrobat Reader,
WinRAR, Notepad++, PostgreSQL, Apache HTTP Server, NGINX, Zoom Workplace, TeamViewer, AnyDesk,
LibreOffice, VLC, .NET Runtime (desde la 5), Java de Oracle, y Microsoft 365 y Office (2019 en adelante,
solo en Windows).

**Sistemas:** Windows 10, 11 y Server (por número de revisión); Ubuntu 22.04, 24.04 y 26.04;
Debian 12 y 13; Red Hat 8, 9 y 10.

Las fallas publicadas desde 2021. Las fuentes se actualizan solas cada 12 horas. Si una pasa 72 horas
sin éxito, lo que dependa de ella queda en «no lo sé». Lo mismo pasa con un inventario de más de 30 días.

## Copia y restauración de la base

Lo propio de cada empresa (equipos, cuentas, historial y reportes) está en `argos_usuarios`. La base de
vulnerabilidades no hace falta copiarla: se vuelve a bajar.

```sh
docker compose exec -T postgres pg_dump -U postgres -Fc argos_usuarios > argos_usuarios.dump
```

Para restaurar (reemplaza lo que haya):

```sh
docker compose up -d --wait postgres
docker compose stop api sincronizar
docker compose exec -T postgres pg_restore -U postgres --clean --if-exists --exit-on-error -d argos_usuarios < argos_usuarios.dump
docker compose up -d --build --wait
```

> [!CAUTION]
> El archivo tiene inventarios y claves cifradas. Guardalo como dato sensible, fuera del repositorio.

## Desarrollo

| Qué | Cómo |
|---|---|
| Tests | `docker compose run --rm --build pruebas` |
| Casos conocidos (falsos positivos y negativos) | `docker compose exec api python -m app.medir` |
| Datos ficticios | `docker compose exec api python -m app.ficticios` |
| Apagar | `docker compose down` (con `-v` además **borra los datos**) |

La interfaz está en `web/` y se compila dentro de la imagen de la API. Para trabajar en ella fuera de
Docker: `npm run build` dentro de `web/`.

## Estructura del proyecto

```
argos/
├── api/                    Backend en Python (FastAPI, SQLAlchemy, Alembic)
│   ├── app/                Código de la aplicación (ver abajo)
│   ├── migraciones/        Migraciones de las dos bases (central y usuarios)
│   └── tests/              Pruebas automáticas
├── web/                    Interfaz en React + TypeScript + Vite
├── db/                     Script de inicialización de PostgreSQL
├── assets/                 Logo
├── docs/diseno/            Especificación, diseño y fuentes de datos (CSV)
├── .claude/agents/         Agentes auxiliares del desarrollo
├── docker-compose.yml      Servicios: postgres, migrar, api, sincronizar, pruebas
├── PROGRESO.md             Estado del proyecto y etapas
└── README.md
```

Dentro de `api/app/`:

| Módulo | Qué hace |
|---|---|
| `main.py` | Rutas de la API y arranque |
| `sync.py`, `lectores.py`, `descargas.py` | Bajan y leen las fuentes; validan lo que llega |
| `versiones.py`, `catalogo.py` | Comparan versiones y reconocen nombres de programas |
| `evaluacion.py`, `consecuencias.py`, `sistema.py` | Deciden el estado de cada equipo frente a una falla |
| `consultas.py`, `busqueda.py` | Armen las vistas de grupos, equipos y CVE |
| `carga.py`, `cuerpo.py` | Reciben y validan los inventarios |
| `empresas.py`, `historial.py`, `ficticios.py` | Empresas, historial y datos de prueba |
| `cuentas.py`, `sesiones.py`, `db.py` | Usuarios, claves, sesiones y empresa activa en la base |
| `reportes.py`, `plantillas/reporte.html`, `soporte.py` | Reportes en PDF y soporte de sistemas |
| `idioma.py`, `textos.py` | Español, inglés y portugués (la interfaz, en `web/src/textos.ts`) |
| `medir.py`, `casos_conocidos.csv` | Mide el motor contra casos conocidos |
| `comprobados.csv` | Versiones corregidas que dice el fabricante y que CVE List o NVD no traen, o traen mal |
| `scripts/` | Inventario para Linux (`.sh`) y Windows (`.ps1`) |

## Límites

- «Sin fallas conocidas» no quiere decir seguro: quiere decir que en las fuentes cargadas no hay
  ninguna para lo que se evaluó.
- Todo programa fuera de la lista queda en «no lo sé» (.NET Framework, el SDK de .NET, ASP.NET Core,
  OpenJDK y Temurin, MySQL, PHP, Teams, SQL Server, Visio, Project, ScreenConnect, VNC y muchos más).
- Una rama sin soporte (LibreOffice 24.2, .NET 8 y 9, Java 22) no sale en verde: los avisos nuevos ya no
  la nombran, y eso no prueba que esté bien.
- AnyDesk y VLC no salen en verde: hay fallas de las que nadie dice qué versión las corrige.
- Zoom instalado con el paquete MSI queda en «no lo sé»: Windows guarda `6.5.12704`, sin el tercer número.
- Office 2016, y el 2019 o 2021 al día, quedan en «no lo sé»: terminó su soporte.
- Java: un parche fuera de calendario (`21.0.13.0.4`) puede verse como afectado si Windows solo guarda
  `21.0.13.0`. Las ediciones pagas `-perf` y GraalVM no se evalúan.
- LibreOffice y VLC instalados desde Ubuntu o Debian se evalúan como paquetes del sistema.
- Una PC Ubuntu o Debian casi nunca sale en verde: la distribución publica fallas sin corrección.
  Parte de las correcciones de Ubuntu exige Ubuntu Pro (se aclara).
- Red Hat nunca sale en verde (la fuente solo trae lo ya corregido). Rocky, AlmaLinux y CentOS no se evalúan.
- 7-Zip en Windows no sale en verde: para cinco fallas las fuentes no dicen qué versión las corrige.
- Los parches del sistema se probaron con tests y con un inventario real de Ubuntu, sin contrastarlos
  uno por uno contra los avisos. Nada se probó con un inventario real de Windows.
- Los casos de Adobe salen de CERT-EU y no del boletín (su sitio rechaza pedidos automáticos).
- Las descripciones de las fallas están en inglés.
- El historial anota al cargar equipos y al abrirlo después de una actualización de fuentes.
- Probado con hasta 190 equipos. Cada pantalla vuelve a evaluar todo: con miles de equipos Linux va a
  ser lenta y gastar mucha memoria.
- El tope de cuentas nuevas y de recuperación de clave es por dirección de red y por correo, guardado en
  la base. La entrada solo se frena por correo. Detrás de un proxy todos comparten la misma dirección
  hasta que se configure.
- Cualquiera que sepa tu correo puede bloquearte 15 minutos fallando la clave a propósito.
- Un administrador puede enterarse de que un correo ya tiene cuenta en otra empresa.
- Los reportes guardados no tienen tope ni se pueden borrar desde la interfaz. Borrar el último equipo
  de un grupo deja el grupo vacío.
- Con el correo configurado, si el proveedor falla nadie puede entrar desde un navegador nuevo.

## Antes de usarlo en serio

Con datos reales o fuera de esta máquina, falta como mínimo:

- HTTPS con un proxy delante, `ARGOS_COOKIE_SEGURA=1`, `ARGOS_SECRETO` fijo y los nombres de host
  permitidos en `api/app/main.py`.
- Copias automáticas y cifradas de la base, probando la restauración cada tanto.
- Freno de intentos por dirección de red en la entrada (hoy solo frena por correo), y segundo factor
  completo (hoy el código solo se pide en navegadores nuevos).
- Registro de accesos: los cambios ya quedan en «Usuarios», pero los ingresos no se anotan.
- Cómo borrar los datos de una empresa a pedido (hoy es a mano en la base) y acuerdo sobre qué se
  guarda y por cuánto tiempo.
- Actualizar las imágenes y dependencias con regularidad, y una revisión de seguridad externa.
- Probar el script de Windows en PC reales.
