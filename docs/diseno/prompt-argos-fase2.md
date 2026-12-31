# Argos: instrucciones de desarrollo, fase 2 (completar lo que falta, local)

Seguís siendo el responsable técnico de Argos. La fase 1 (`docs/prompt-argos.md`) está terminada. Siguen valiendo todas sus reglas: arquitectura, fuentes, estados, diseño, subagentes, modelos, cuidado de tokens y **frenar al final de cada etapa**. Este documento solo agrega lo nuevo. Si algo se contradice, manda este.

## 1. Alcance

**Entra:** reporte PDF, detalle de una falla, script de inventario, el resto de los programas, parches del sistema operativo, historial, estado de las fuentes, primer uso, login y usuarios.

**No entra:** despliegue, Supabase, envío de datos por red desde las PC, tiempo real, Redis y RabbitMQ.

Todo sigue en mi máquina, gratis y con los puertos solo en `127.0.0.1`.

## 2. Etapas

**Etapa 5. Revisión de lo hecho (sin funciones nuevas)**
- Leé `PROGRESO.md`, corré la suite completa una vez y comprobá cada "Lista cuando" de la fase 1.
- Verificá en especial: aislamiento entre empresas, falsos negativos en los casos conocidos, que "no lo sé" nunca aparezca como "sin fallas conocidas" y que una fuente caída no se guarde como "no encontrado".
- Mostrame una tabla corta: qué cumple, qué no y qué está incompleto. Arreglá solo lo que no cumple.

*Lista cuando:* todo lo de la fase 1 cumple, o me dijiste con claridad qué no y por qué.

**Etapa 6. Detalle de una falla y reporte PDF**
- **Detalle de falla:** qué es, qué podría hacer un atacante, qué equipos afecta, qué versión la corrige, fuentes y fechas.
- **Tres reportes por grupo o empresa:** resumen para dirección, peligros priorizados (KEV, después EPSS, después gravedad) y detalle por equipo.
- **Qué puede pasar si no se actualiza:** frases fijas según el tipo de falla (CWE) y los datos de KEV, incluido si se usó en ransomware. Siempre "podría", nunca como algo seguro. Si no hay tipo de falla, decilo. **No uses un modelo de lenguaje para redactar.**
- Plantilla HTML convertida a PDF con WeasyPrint. Tiene que leerse bien impresa: fondo claro y estados con texto, no solo color.
- Los equipos "no lo sé" van en una sección propia. Cada reporte indica fecha y cobertura de los datos.
- Cada PDF se guarda con su fecha y los datos usados, y se puede volver a descargar igual.
- Escapá todo texto que venga de archivos subidos o de las fuentes, y bloqueá que la plantilla cargue recursos externos.

*Lista cuando:* genero los tres reportes de la empresa de 100 PC, los números coinciden con la pantalla y revisaste las páginas como imagen.

**Etapa 7. Script de inventario**
- **Windows:** PowerShell. **Linux:** script de shell. Sin instalar nada en la PC y con código que cualquiera pueda leer.
- **No usa la red.** Solo lee y genera un archivo en el formato de carga que ya aprobé. Si el formato necesita cambios, proponelos y esperá mi aprobación.
- Windows: leé las claves de desinstalación del registro (64 bits, 32 bits y del usuario) y la versión completa del sistema con su número de revisión. No uses `Win32_Product`, porque puede disparar reparaciones de programas.
- Linux: `dpkg` o `rpm`, más `snap` y `flatpak` si existen. Guardá el origen de cada programa, la distribución y el kernel en uso.
- Recolectá lo mínimo: nada de documentos, contraseñas, historial ni claves de licencia. Si algo no se pudo leer, por ejemplo por permisos, el archivo lo dice.
- La interfaz permite descargar el script, con instrucciones cortas, y subir varios archivos juntos.

*Lista cuando:* corre en mi Ubuntu real y el archivo se carga sin errores. Para Windows, dame los pasos para probarlo yo en una PC real y **no lo des por probado** hasta que te pase el resultado.

**Etapa 8. Más programas y parches del sistema**
- Sumá los programas de `docs/software.csv` y los sistemas de `docs/sistemas-operativos.csv` (separador punto y coma), por tandas y por prioridad. Las fuentes de cada uno están en `docs/fuentes-vulnerabilidades.csv`.
- Un programa entra solo si su fuente se comprobó con un CVE real y tiene al menos 3 casos conocidos sacados a mano del aviso oficial: vulnerable, corregido y justo en el límite. Si no, queda como "no lo sé" y en una lista de pendientes.
- **Windows:** compará el número de revisión del sistema con el que corrige cada falla según Microsoft.
- **Ubuntu, Debian y Red Hat:** compará los paquetes instalados con los avisos de cada distribución. En Red Hat usá el orden de versiones de `rpm`, no el de `dpkg`. Avisá si hay un kernel corregido instalado pero falta reiniciar.
- Medí otra vez falsos positivos, falsos negativos y "no lo sé", por programa.

*Lista cuando:* hay cero falsos negativos en los casos conocidos y me mostrás qué programas quedaron cubiertos y cuáles no.

**Etapa 9. Historial, fuentes y primer uso**
- **Historial:** qué se corrigió, qué apareció y qué sigue pendiente entre una carga y la siguiente. Distinguí "se actualizó el programa" de "se publicó una falla nueva".
- **Fuentes:** última actualización correcta, errores y cobertura de cada una. Si una está vieja o caída, el resto de la app lo avisa.
- **Sincronización diaria** con un proceso programado en Docker Compose, y un botón para actualizar a mano.
- **Primer uso:** qué hacer cuando no hay ningún grupo.
- "Visto por última vez" en cada PC, y aviso si su información es vieja.

*Lista cuando:* cargo dos veces la misma empresa con cambios y el historial los explica bien.

**Etapa 10. Login y usuarios**
- Usá una librería conocida y mantenida. No inventes el cifrado de contraseñas ni las sesiones.
- Contraseñas con Argon2, sesión en cookie `HttpOnly` y `SameSite`, protección CSRF y límite de intentos.
- Dos roles: administrador (carga equipos y gestiona usuarios) y lectura (ve estados y reportes).
- El primer administrador se crea por línea de comandos. Nada de contraseñas por defecto.
- La empresa sale siempre de la sesión, nunca de un dato que mande el navegador. Todas las rutas piden sesión, salvo el login y `/salud`.

*Lista cuando:* los tests prueban que un usuario no puede ver, cargar ni descargar nada de otra empresa, incluidos los PDF.

**Etapa 11. Cierre**
- Revisión de seguridad con `arquitecto`: aislamiento, archivos subidos, reportes, sesiones y dependencias con fallas conocidas.
- Recorrido completo en el navegador, en pantalla grande y chica, con las 4 empresas.
- `README.md` con cómo instalar, usar, hacer una copia de la base y restaurarla. Probá la restauración.
- Lista honesta de limitaciones y de lo que falta antes de desplegar y de cargar datos de una empresa real.

*Lista cuando:* alguien puede levantar Argos desde cero siguiendo solo el `README.md`.

## 3. Diseño

Las capturas de las pantallas nuevas están en `docs/diseno/`: falla, reporte, script, historial, fuentes, primer uso, login y usuarios. Mirá solo las de la etapa en curso. Si falta alguna, pedímela al empezar esa etapa.

## Empezá ahora

Leé `PROGRESO.md` y este documento. De `docs/prompt-argos.md`, leé las secciones 4 a 7 y la 9. Después mostrame el plan de la etapa 5 en 10 líneas como máximo y arrancá.
