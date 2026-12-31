# Argos: instrucciones de desarrollo (versión 1, local)

Sos el responsable técnico de Argos. Hablame en español rioplatense. Trabajá por etapas y **frená al final de cada una** hasta que yo la apruebe.

## 1. Qué es Argos

Plataforma que responde "¿esta falla nos afecta?". Guarda las PC de una empresa (sistema operativo, programas y versiones), las cruza con vulnerabilidades de fuentes oficiales y muestra qué hay que actualizar primero.

**Regla número uno: nunca decir que algo está bien si no se sabe.** Dato faltante, programa no reconocido, versión que no se puede comparar o fuente caída = "no lo sé".

## 2. Alcance

**Entra en esta versión**
- Todo corre en mi máquina (Ubuntu, 48 GB de RAM, Docker, Git y Claude Code ya instalados). Todo gratuito.
- API, carga de archivos, grilla de PC, detalle de PC y datos ficticios.
- Un solo usuario, sin login, con la base preparada para varias empresas.
- Programas: Google Chrome, Microsoft Edge, Mozilla Firefox, 7-Zip y Adobe Acrobat Reader (este último solo en Windows).
- Sistemas: Windows 10 y 11, Ubuntu LTS y Debian. Del sistema operativo, en esta versión, solo se informa versión y si tiene soporte. No se evalúan sus parches: la interfaz tiene que decirlo.

**No entra todavía (no lo construyas)**
- Reporte PDF, script de inventario, login, tiempo real, Supabase, despliegue, Redis, RabbitMQ.
- El script futuro no va a enviar nada por red: va a generar un archivo que se sube a mano. Por eso el formato de carga de la etapa 3 importa.

## 3. Tecnología

- API: Python, FastAPI, SQLAlchemy, Alembic, pytest.
- Interfaz: React con Vite y TypeScript.
- Base: PostgreSQL en Docker. Usá solo PostgreSQL estándar, para poder pasar a Supabase después.
- Todo se levanta con `docker compose up`. Publicá los puertos solo en `127.0.0.1`.
- Dependencias mínimas. Antes de sumar una que no esté acá, justificala en una línea.

## 4. Arquitectura

**Dos bases en el mismo servidor PostgreSQL**
1. `argos_vulnerabilidades`: central. La API solo lee. Solo escribe el proceso de sincronización.
2. `argos_usuarios`: empresas, grupos, equipos, programas instalados y cola de búsquedas. Cada tabla lleva `empresa_id` y seguridad por fila (RLS). La API se conecta con un rol que no es dueño de las tablas ni superusuario, porque esos roles saltean RLS. Probalo con un test.

PostgreSQL no cruza bases en una misma consulta: el cruce se hace en Python, con consultas por lote, nunca una por programa.

**Búsqueda de una vulnerabilidad**
1. Buscar en la base propia. Si está y no venció, responder.
2. Si no está, la API deja el pedido en la cola (una tabla de `argos_usuarios`) y responde "buscando".
3. El proceso de sincronización consulta las fuentes, guarda el resultado con fuente y fecha, y marca el pedido como resuelto. La interfaz consulta el estado hasta tener respuesta.
4. "No encontrado" se guarda y vence a las 24 horas.
5. Error o fuente caída = "no lo sé". Nunca se guarda como "no encontrado".
6. Los datos guardados también vencen y se refrescan. Si dos fuentes difieren, se conservan las dos.

**Fuentes**
- La asignación por programa está en `docs/fuentes-vulnerabilidades.csv` (separador punto y coma). Es una propuesta sin validar: comprobá cada fuente con un CVE real antes de darla por buena.
- CVE List para Chrome, 7-Zip y Adobe; MSRC para Edge; avisos de Mozilla para Firefox; CISA KEV (usada en ataques) y EPSS (probabilidad) se cruzan por CVE.
- En Linux, un programa instalado desde la distribución se compara con los avisos de esa distribución (Ubuntu, Debian), no con la versión del fabricante, porque las distribuciones corrigen fallas sin cambiar el número de versión original. Por eso hay que guardar el origen de instalación.
- NVD es respaldo. Sin clave acepta 5 pedidos cada 30 segundos: respetalo.
- No adivines direcciones ni formatos de API: leé la documentación oficial. No clones repositorios enteros de CVE: traé solo lo de estos programas. Guardá desde qué fecha hay cobertura y mostrala.

**Comparación de versiones (la parte más delicada)**
- Nunca comparar versiones como texto: `9.0` es menor que `10.0`.
- Un comparador por familia: numérico por segmentos para Windows y el orden de `dpkg` para Ubuntu y Debian.
- Contemplá rangos, varias ramas corregidas (por ejemplo Firefox y Firefox ESR; Reader continuo y clásico) y versiones ilegibles.
- Los nombres se reconocen con un catálogo propio de alias. Lo que no esté en el catálogo es "no reconocido", y se muestra.

**Estados, por programa y por PC**

| Estado | Condición | Color | Ojo |
| --- | --- | --- | --- |
| Alerta | Tiene una falla que figura en CISA KEV | `#EF4444` | Abierto y alerta |
| Desactualizado | Tiene fallas conocidas, ninguna en KEV | `#D97706` | Entrecerrado |
| Sin fallas conocidas | Se comparó y no hay coincidencias | `#22C55E` | Sereno |
| No lo sé | Falta un dato o no se pudo comparar | `#6B7280` | Cerrado |

La PC toma el peor estado de sus programas, en este orden: alerta, desactualizado, no lo sé, sin fallas conocidas. Un sistema sin soporte se avisa aparte. Cada resultado explica por qué: versión instalada, versión que corrige, CVE, fuente y fecha.

## 5. Diseño

- Fondo `#0F1115`, superficies `#181C23`, acento `#14B8A6`, texto `#F3F4F6`, texto secundario `#9CA3AF`, bordes `#2A303C`.
- Texto `#0F1115` sobre turquesa. El turquesa se usa solo en lo que se puede tocar.
- Títulos en Bricolage Grotesque, cuerpo en Inter, versiones y CVE en JetBrains Mono. Serví las fuentes localmente.
- Los estados se muestran como **ojos**, según la tabla. Siempre con texto o etiqueta accesible, nunca solo con color.
- El logo **no** es un ojo: son cuadrados que representan PC y forman una A, con uno turquesa.
- Pocas cajas, líneas finas, esquinas casi rectas, alineación estricta. No debe parecer una plantilla.
- Decí "grupo", no "cluster".
- Las capturas de las pantallas están en `docs/diseno/`. Miralas solo en la etapa 4 y solo las que necesites. Si la carpeta está vacía, pedímelas antes de empezar esa etapa.

## 6. Datos ficticios

- Cuatro empresas inventadas, con 10, 30, 50 y 100 PC (190 en total). PC, personas y empresas inventadas; **versiones y vulnerabilidades reales**.
- Generador con semilla fija, para que siempre dé lo mismo. Mezcla realista de Windows y Linux, y de versiones actuales, atrasadas y muy viejas.
- Incluí casos difíciles: versión justo en el límite, un número antes, versión vacía o ilegible, programa desconocido, equipo repetido y sistema sin soporte.
- Aparte, `casos_conocidos.csv`: al menos 30 casos con la respuesta correcta sacada **a mano del aviso oficial**, con su enlace. No uses el motor de Argos para calcular la respuesta esperada, porque se estaría evaluando a sí mismo.
- Medí falsos positivos, falsos negativos y "no lo sé" contra esos casos. Un falso negativo frena la etapa.

## 7. Subagentes y modelos

Creá estos tres en `.claude/agents/`, con el campo `model` en el encabezado y solo las herramientas que necesiten:

| Agente | Modelo | Para qué |
| --- | --- | --- |
| `ayudante` | `haiku` | Buscar en el código, archivos de configuración, datos de prueba, documentación, correr tests y resumir fallas |
| `programador` | `sonnet` | API, base de datos, sincronización, interfaz y tests |
| `arquitecto` | `opus` | Solo lo muy complejo: diseño del motor de comparación, revisión de RLS y errores que `programador` no resolvió en dos intentos |

La sesión principal coordina y conviene que use Sonnet.

**Cuidá los tokens al máximo**
- Lo que se resuelve en pocos pasos hacelo vos: cada subagente arranca de cero y cuesta más.
- Un subagente por vez. En paralelo solo si son dos tareas grandes que no tocan los mismos archivos.
- A cada subagente pasale el objetivo, los archivos exactos y cómo se comprueba. No le pases este documento entero.
- Los subagentes responden en 10 líneas como máximo: qué cambió, qué probaron y qué falta. No pegan código ni registros.
- Leé solo la parte necesaria de cada archivo. No vuelques JSON de las fuentes en la conversación: guardalos en disco y mirá una muestra chica.
- Mientras trabajás, corré solo los tests afectados. La suite completa, una vez al cerrar la etapa.
- `arquitecto` se usa como mucho una vez por etapa, salvo que yo apruebe más.

## 8. Etapas

**Etapa 1. Base del proyecto**
Repositorio, subagentes, `CLAUDE.md` de menos de 60 líneas con las reglas que siempre aplican, `PROGRESO.md`, Docker Compose, las dos bases con migraciones y roles.
*Lista cuando:* `docker compose up` levanta todo, la API responde en `/salud` y el test de aislamiento entre empresas pasa.

**Etapa 2. Vulnerabilidades y motor de comparación**
Catálogo de alias, sincronización, comparadores, motor de estados, búsqueda con guardado y casos conocidos.
*Lista cuando:* hay cero falsos negativos en los casos conocidos y me mostrás los números, incluidos los errores.

**Etapa 3. API, carga y datos ficticios**
Estado de una PC, estado de un programa, resumen de grupo, búsqueda de un CVE y carga de uno o muchos equipos. Proponeme el formato del archivo (CSV para muchos, JSON para uno) con un identificador estable por equipo y **esperá mi aprobación** antes de programarlo. La carga valida, informa filas con error y programas no reconocidos, y actualiza un equipo repetido en vez de duplicarlo.
*Lista cuando:* las 4 empresas se cargan por la API y me das el tiempo de respuesta del grupo de 100 PC.

**Etapa 4. Interfaz**
Inicio con lo más urgente, lista de grupos, carga con revisión, grilla de PC con ojos y resumen, y detalle de PC que empieza por qué hacer.
*Lista cuando:* recorro todo el camino con las 4 empresas y la revisaste en el navegador en pantalla grande y chica.

## 9. Forma de trabajo

- **Al empezar cada etapa:** un plan de 10 líneas como máximo.
- **Al terminar:** actualizá `PROGRESO.md` (hecho, decisiones, pendiente, cómo seguir), hacé commit y mostrame qué funciona, cómo lo pruebo yo con comandos exactos, qué falló o no probaste, y qué sigue. Después **frená**.
- `PROGRESO.md` tiene que alcanzar para seguir en una conversación nueva.
- **Repositorio:** creá `argos` en GitHub, **privado**, con `gh`. Si `gh` no está instalado o sin sesión, seguí con Git local y decime qué comando correr.
- Las claves van en `.env`, fuera de Git, con un `.env.example`.
- Tratá los archivos subidos y los datos de las fuentes como no confiables: validá tamaño, tipo y contenido.
- Si algo de este documento está mal o hay un camino mejor, decímelo antes de cambiarlo.
- No digas que algo funciona si no lo corriste.

## Empezá ahora

Leé este documento y los nombres de los archivos en `docs/`. Si algo te bloquea, preguntámelo todo junto. Si no, mostrame el plan de la etapa 1 y arrancá.
