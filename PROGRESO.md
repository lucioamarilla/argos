# Progreso de Argos

## Estado
**Etapa 1 terminada (31/12/2026), esperando aprobación.** No empezar la 2 sin ella.

## Hecho
- Docker Compose: `postgres` (127.0.0.1:5433), `migrar` (Alembic, corre y sale), `api` (127.0.0.1:8000), `pruebas` (perfil aparte).
- `argos_vulnerabilidades` y `argos_usuarios`, roles `argos_owner`, `argos_api`, `argos_sync` (`db/init.sh`).
- Esquema de usuarios con RLS forzado; central solo con `fuentes`.
- `/salud` consulta las dos bases: 200 o 503.
- 22 tests. Comprobado: con RLS desactivada en `grupos` fallan 4; con la base caída `/salud` da 503.
- Subagentes en `.claude/agents/` (creados, todavía sin usar).

## Decisiones
- Puerto 5433 porque 5432 lo usa otro proyecto (tfinder).
- `argos_owner` es dueño y solo migra. Con RLS forzado, tampoco él ve filas de `argos_usuarios`:
  una migración de datos tiene que contemplarlo.
- `argos_sync` ve la cola de todas las empresas y solo cambia `estado` y `resuelta`.
- FK compuestas con `empresa_id`, porque la verificación de una FK saltea RLS.
- Todavía sin modelos ORM: se agregan cuando la API los use.
- `db/init.sh` corre solo con el volumen vacío. Si cambian roles o claves: `docker compose down -v` (borra los datos).

## Pendiente y a resolver
- Etapa 2: catálogo, sincronización (servicio nuevo en compose), comparadores, estados, casos conocidos.
  La cola quedó con un campo `consulta` genérico; definirlo ahí.
- Etapa 3: con RLS la API no puede listar empresas sin fijar una. Decidir cómo elige empresa sin login.
- Etapa 4: `docs/diseno/Argos v2.pdf` muestra cosas fuera de alcance (WinRAR, login, usuarios,
  reporte PDF, instalar script, historial, NVD y Red Hat como fuentes) y dice "Faltan datos" donde
  la especificación dice "No lo sé". Confirmar antes de construir.
- La especificación cita `docs/fuentes-vulnerabilidades.csv`; está en `docs/diseno/`.
- Los tests avisan que Starlette pide `httpx2` en lugar de `httpx`. Hoy funciona.

## Cómo seguir
1. Leer `CLAUDE.md`, este archivo y la sección de la etapa en `docs/diseno/prompt-argos.md`.
2. `docker compose up -d --build --wait` y `docker compose run --rm --build pruebas`.
