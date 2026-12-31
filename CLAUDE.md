# Argos

Responde "¿esta falla nos afecta?". Especificación completa: `docs/diseno/prompt-argos.md`.
Estado y cómo seguir: `PROGRESO.md`. Hablar en español rioplatense.

## Reglas que siempre aplican
- **Nunca decir que algo está bien si no se sabe.** Dato faltante, programa no reconocido,
  versión no comparable o fuente caída = "no lo sé". Nunca se guarda como "no encontrado".
- Trabajar por etapas y frenar al final de cada una hasta que se apruebe.
- Plan de 10 líneas como máximo al empezar; al terminar, `PROGRESO.md`, commit y resumen.
- No decir que algo funciona si no se corrió.
- Si algo de la especificación está mal o hay un camino mejor, avisar antes de cambiarlo.
- Dependencias mínimas; justificar en una línea cada una que no esté en la especificación.
- Puertos solo en `127.0.0.1`. Claves en `.env`, fuera de Git.
- Archivos subidos y datos de fuentes son no confiables: validar tamaño, tipo y contenido.
- Decir "grupo", no "cluster".
- Texto visible nuevo: con `tr()` (API) o `t()` (web) y su traducción en `textos.py` / `textos.ts`.

## Base de datos
- PostgreSQL estándar. La API solo lee `argos_vulnerabilidades`; solo escribe la sincronización.
- Toda tabla de `argos_usuarios` lleva `empresa_id`, RLS forzado y política; FK compuestas con `empresa_id`.
- La API usa `argos_api` y fija la empresa con `app.db.fijar_empresa` en cada transacción.
- Versiones: nunca compararlas como texto. Cruce en Python por lotes.

## Comandos
- Levantar: `docker compose up -d --build --wait`
- Tests: `docker compose run --rm --build pruebas`
- Solo algunos: `docker compose run --rm --build pruebas pytest -q -p no:cacheprovider tests/test_salud.py`
- Datos ficticios: `docker compose exec api python -m app.ficticios`.
- Interfaz (`web/`): se compila con la imagen; en local, `npm run build` dentro de `web/`.
- Medir el motor: `docker compose exec api python -m app.medir` (requiere datos sincronizados).

## Tokens y subagentes
- Lo de pocos pasos se hace en la sesión principal. Un subagente por vez.
- Pasarle objetivo, archivos exactos y cómo se comprueba. `arquitecto`: máximo una vez por etapa.
