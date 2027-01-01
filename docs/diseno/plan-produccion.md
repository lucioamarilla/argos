# Plan: de piloto a producto

Fecha: 31/12/2026. Arranca después de aprobar las etapas 12 a 15 y la revisión de hoy.
Cada etapa termina con `PROGRESO.md`, commit y una pausa para aprobación.
Lo que no sea código (dominio, legal, PCs de prueba, destino de las copias) lo decide el usuario.

## Decisiones previas (bloquean etapas 16 a 20)

1. **Modelo de entrega.** ¿Argos lo aloja la empresa (SaaS, varias empresas en un servidor) o se instala
   en el servidor de cada cliente? El SaaS exige más en etapas 17 a 20. Recomendado: SaaS.
2. **Dominio propio** (recomendado) en lugar de DuckDNS. DuckDNS sirve solo para pruebas.
3. **Marco legal y jurisdicción** de los datos (por ejemplo, Argentina: Ley 25.326). Un abogado revisa los textos.
4. **PCs reales para probar** el script de inventario: cuántas, qué Windows y qué Ubuntu o Debian.
5. **Destino de las copias cifradas** (otra región o proveedor, y quién tiene la clave de cifrado).

## Etapas

### Etapa 16: hosting con HTTPS
- Servidor (Oracle Always Free o el que elijas), Docker, Caddy con certificado automático.
- Solo 80 y 443 abiertos al público. Postgres, API y sincronización siguen en `127.0.0.1` o en la red interna.
- `ARGOS_COOKIE_SEGURA=1`, `ARGOS_SECRETO` fijo, hosts reales en `TrustedHostMiddleware`, HSTS en el proxy.
- Caddy pasa la IP real; la API confía en ella solo desde el proxy (así el freno por IP de la etapa 17 sirve).
- **Cierre:** `https://` con certificado válido; la cookie sale con `Secure`; `/salud` responde desde afuera;
  un puerto cerrado no responde desde afuera.

### Etapa 17: entrada más firme
- Freno de intentos por dirección de red, además del de correo. Se arregla el bloqueo por correo que deja
  a cualquiera trabar una cuenta 15 minutos.
- Segundo factor completo para administradores (código por app, TOTP), con códigos de respaldo.
- Registro de ingresos y salidas en «Usuarios» (éxitos y fallos, sin guardar la clave).
- **Cierre:** pruebas automáticas de cada freno; recorrido manual de entrada, salida y código de respaldo.

### Etapa 18: operación
- Copia automática y cifrada de `argos_usuarios` (`pg_dump` programado), enviada fuera del servidor.
- Restauración de prueba una vez por mes, anotada en `PROGRESO.md`.
- Monitoreo: `/salud`, alerta por correo si la sincronización lleva más de 72 horas sin éxito, logs rotados.
- Rotación de secretos y de claves de base; procedimiento escrito.
- **Cierre:** una copia restaurada en un proyecto aparte con los mismos datos; una alerta recibida en prueba.

### Etapa 19: calidad y dependencias
- Integración continua: tests, compilación de la web, `pip-audit`, `npm audit` y escaneo de imágenes.
- Actualizaciones de dependencias con frecuencia fija (Renovate o Dependabot).
- Pillow 13.0.0 (aviso sin corrección) se revisa: se actualiza o se deja documentado con el motivo.
- **Cierre:** un cambio que rompe un test no llega a `main`; la lista de avisos queda en cero o justificada.

### Etapa 20: datos, privacidad y legal
- Qué se guarda, por cuánto tiempo, y cómo se borra una empresa a pedido (hoy es a mano en la base).
- Exportar los datos de una empresa en un archivo.
- Textos de términos y privacidad, y la aceptación al crear la empresa. Revisados por un abogado.
- Los reportes guardados con tope y la forma de borrarlos.
- **Cierre:** borrar una empresa deja la base sin rastros de ella (probado); textos aprobados.

### Etapa 21: validación con datos reales
- Script de Windows corrido en PCs reales (decisión 4): comparar lista de programas y `winver` con la PC.
- Contrastar a mano los parches del sistema contra los avisos de cada distribución.
- Decidir la propuesta de 7-Zip y la revisión de los casos de Adobe.
- Piloto con una empresa real, en paralelo con el uso normal, sin compromiso de disponibilidad.
- **Cierre:** el piloto dura al menos dos semanas sin errores que cambien una conclusión.

### Etapa 22: revisión externa y lanzamiento
- Revisión de seguridad externa, con alcance escrito y fecha. Se corrige lo que aparezca.
- Documentación para el cliente: instalación o alta, uso, soporte y límites, en los tres idiomas.
- Plan de respuesta a incidentes y de cambios, y qué se avisa al cliente.
- **Cierre:** revisión sin hallazgos críticos abiertos; documentación aprobada; decisión de lanzamiento tuya.

## Fuera de este plan (por ahora)
- Facturación y planes de precio: se decide después del piloto.
- Envío de datos desde las PC por red (hoy se sube un archivo a mano).
- Tiempo real, Redis, RabbitMQ: no hacen falta para el tamaño actual.
