# Argos

Responde una pregunta: **¿esta falla nos afecta?** Cargás el inventario de las PC de una empresa y
Argos dice qué actualizar primero. Si no puede saberlo, dice "no lo sé"; nunca lo da por bueno.

Es una versión para correr en una sola máquina. **No está lista para publicarse en internet ni para
cargar datos de empresas reales**: antes leé [Límites](#límites) y [Antes de usarlo en serio](#antes-de-usarlo-en-serio).

## Instalar

Hace falta Docker con Compose, unos 3 GB de disco e internet.

```sh
cp .env.example .env
```

Editá `.env`: poné cuatro claves propias (solo letras y números) y un `ARGOS_SECRETO` largo.
`openssl rand -hex 24` genera una. Las claves de la base se fijan la primera vez: cambiarlas
después en `.env` no las cambia en la base.

```sh
docker compose up -d --build --wait
docker compose logs -f sincronizar      # esperar "Listo epss" (la primera vez, unos 15 minutos)
```

Creá la primera cuenta. Pide la clave dos veces (12 caracteres o más) y crea la empresa si no existe:

```sh
docker compose exec api python -m app.cuentas crear-admin "Mi empresa" yo@ejemplo.com "Mi nombre"
```

Abrí http://127.0.0.1:8000 y entrá.

Para probar con datos inventados: `docker compose exec api python -m app.ficticios` carga cuatro
empresas (10, 30, 50 y 100 PC). Para verlas, creá un administrador de cada una con el comando de
arriba, usando su nombre exacto y un correo distinto por empresa, por ejemplo
`"Cooperativa Los Ceibos (ficticia)"`.

## Usar

1. **Juntar el inventario.** En "Cargar equipos" se descargan los scripts. No envían nada: escriben un
   archivo JSON.
   - Linux: `sh argos-inventario.sh -g "Ventas" -o pc.json`
   - Windows (PowerShell): `powershell -ExecutionPolicy Bypass -File argos-inventario.ps1 -Grupo "Ventas" -Salida pc.json`
     (**este script todavía no se probó en un Windows real**).
2. **Cargarlo.** Se pueden subir varios archivos juntos, JSON o CSV, y revisarlos antes de guardar.
3. **Mirar.** Inicio (qué hacer primero), Grupos, cada PC, "¿Nos afecta?" con un número CVE,
   Historial, Reportes en PDF y Fuentes.

Cada usuario pertenece a una empresa. Un administrador carga equipos e invita usuarios; "solo
lectura" mira y genera reportes. Argos no manda correos: la clave provisoria de un invitado se ve una
sola vez en pantalla. Si nadie puede entrar:
`docker compose exec api python -m app.cuentas cambiar-clave yo@ejemplo.com`.

### Formato CSV

UTF-8, separado por `;`, una fila por programa instalado:

```
identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario;compilacion
pc-001;ADM-01;Administración;windows 11;25H2;Google Chrome;141.0.7390.55;;2026-10-01;10.0.26200.6725
```

`fecha_inventario` y `compilacion` son opcionales. Sin `compilacion` (la revisión de Windows) los
parches del sistema quedan en "no lo sé". En Linux, `origen` dice cómo se instaló el programa:
`distro`, `fabricante`, `snap` o `flatpak`. Límites: 5 MB y 20.000 filas por archivo; 2.000 equipos por
empresa y 100 versiones distintas de un mismo programa o paquete.

## Qué evalúa

- **Programas (11):** Chrome, Edge, Firefox, Thunderbird, 7-Zip, Adobe Acrobat Reader, WinRAR,
  Notepad++, PostgreSQL, Apache HTTP Server y NGINX.
- **Sistemas:** Windows 10, 11 y Server (por número de revisión); Ubuntu 22.04, 24.04 y 26.04;
  Debian 12 y 13; Red Hat 8, 9 y 10.
- Fallas publicadas desde 2021. Las fuentes se actualizan solas cada 12 horas; si una pasa 72 horas
  sin éxito, lo que dependa de ella queda en "no lo sé". Lo mismo con un inventario de más de 30 días.

## Copia de la base y restauración

Lo propio (empresas, equipos, cuentas, historial y reportes) está en `argos_usuarios`. La base de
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

El archivo tiene inventarios y claves cifradas: guardalo como un dato sensible, fuera del repositorio.

## Desarrollo

- Tests: `docker compose run --rm --build pruebas`
- Casos conocidos (falsos positivos y negativos): `docker compose exec api python -m app.medir`
- Interfaz: está en `web/` y se compila dentro de la imagen.
- `docker compose down` apaga; `docker compose down -v` además **borra los datos**.

## Límites

- "Sin fallas conocidas" no quiere decir seguro: quiere decir que en las fuentes cargadas no hay
  ninguna para lo que se evaluó.
- Todo programa fuera de la lista queda en "no lo sé" (.NET, Office, Java, MySQL, PHP, VLC, Zoom,
  Teams, LibreOffice, SQL Server, clientes de acceso remoto y muchos más).
- Una PC Ubuntu o Debian casi nunca sale en verde: la distribución publica fallas sin corrección.
  Parte de las correcciones de Ubuntu exige Ubuntu Pro (se aclara).
- Red Hat nunca sale en verde (la fuente solo trae lo ya corregido). Rocky, AlmaLinux y CentOS no se
  evalúan.
- 7-Zip en Windows no sale en verde: para cinco fallas las fuentes no dicen qué versión las corrige.
- Los parches del sistema se probaron con tests y con un inventario real de Ubuntu, sin contrastarlos
  uno por uno contra los avisos. Nada se probó con un inventario real de Windows.
- Los casos de Adobe salen de CERT-EU y no del boletín (su sitio rechaza pedidos automáticos).
- Las descripciones de las fallas están en inglés.
- El historial anota al cargar equipos y al abrirlo después de una actualización de fuentes.
- Probado con hasta 190 equipos. Cada pantalla vuelve a evaluar todo: con miles de equipos Linux va a
  ser lenta y gastar mucha memoria.
- Cualquiera que sepa tu correo puede bloquearte 15 minutos fallando la clave a propósito.
- Un administrador puede enterarse de que un correo ya tiene cuenta en otra empresa.
- Los reportes guardados no tienen tope ni se pueden borrar desde la interfaz, y no hay forma de
  borrar un equipo.

## Antes de usarlo en serio

Con datos reales o fuera de esta máquina, falta como mínimo:

- HTTPS con un proxy delante, `ARGOS_COOKIE_SEGURA=1`, `ARGOS_SECRETO` fijo y los nombres de host
  permitidos en `api/app/main.py`.
- Copias automáticas y cifradas de la base, probando la restauración cada tanto.
- Freno de intentos que sobreviva a un reinicio y por dirección de red, y segundo factor.
- Registro de accesos y de cambios (quién cargó o borró qué).
- Cómo borrar los datos de una empresa a pedido (hoy es a mano en la base) y acuerdo sobre qué se
  guarda y por cuánto tiempo.
- Actualizar las imágenes y dependencias con regularidad, y una revisión de seguridad externa.
- Probar el script de Windows en PC reales.
