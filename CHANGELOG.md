# Cambios

## 0.4.15

- WHM: el chequeo de actualizaciones usa el listado de releases (incluye prereleases); ``/releases/latest`` devolvía 404 si solo había prereleases.

## 0.4.14

- WHM: declara ``theme=jupiter`` en el wrapper para que la cabecera nativa (stats/búsqueda) cargue sus estilos; sin eso caía en legacy.

## 0.4.13

- WHM: ajusta el estilo del listado para integrarlo mejor con Jupiter (menos cabecera duplicada, tabla neutra, sin filas enteras en rojo).

## 0.4.12

- WHM: detecta nuevas releases en GitHub y permite actualizar desde el panel (instalador verificado con SHA-256, solo root).

## 0.4.11

- Desglose de espacio por colores con fallback ``du`` cuando DiskUsage de cPanel falla (p. ej. cuenta suspendida o caché vacía). Las BBDD sin API pueden aparecer en Otros.

## 0.4.10

- WHM: al pulsar «Revisar» se abre la cuenta y arranca el análisis automáticamente.

## 0.4.9

- WHM: elimina el gráfico de uso de la cabecera; se mantienen ordenación, columna de % y pie.

## 0.4.8

- Corrige el empaquetado en CI con Python 3.9 (``Path.write_text(..., newline=)`` solo existe desde 3.10).

## 0.4.7

- WHM: orden por % de uso del plan (mayor a menor) con selector cuenta/dominio/plan/disco, gráfico de las cuentas más llenas y pie con versión + DenialHost.

## 0.4.6

- WHM: allowlist corregida a ``whm/listaccts/list`` (el listado de cuentas devolvía 500).
- WHM: ``app.js`` pasa a ser un único módulo empaquetado; los imports relativos desde el CGI resolvían mal y dejaban la UI inerte.

## 0.4.5

- El dashboard WHM quedaba inerte: CSP bloqueaba el importmap y no se instalaban `model.js`/`activity.js` en cgi/cct. Los módulos se cargan vía `?action=asset` sin scripts inline.

## 0.4.4

- Envia `Content-type: text/html` antes de la plantilla WHM; sin eso cpsrvd servia text/plain y el navegador mostraba el HTML en crudo.

## 0.4.3

- Envuelve el panel WHM con la plantilla master.tmpl (iframe) para mostrarlo dentro del chrome de WHM, no como pagina suelta.
- El workflow de release usa `gh release upload --clobber` para no fallar si los assets ya se subieron al crear el tag.

## 0.4.2

- Corrige estilos y APIs del panel WHM bajo `/cpsess…/`: los assets ya no usan rutas absolutas `/cgi/…` que rompían la sesión.
- Mantiene `target=_self` para abrir dentro de WHM.

## 0.4.1

- Corrige el AppConfig WHM: el `name` con espacios impedía `register_appconfig` (`App names may only contain letters, numbers, - and _`), así que el icono no aparecía y el instalador hacía rollback.
- Usa `name=cct` + `displayname=CCT Limpieza de espacio` y valida el registro en `/var/cpanel/apps/cct.conf`.

## 0.4.0

- Añade panel **WHM solo root** para listar cuentas, analizar y borrar candidatos en el home del cliente sin entrar a su cPanel. No toca rutas del sistema.
- Registra auditoría mensual por cuenta en `~/.cct/audit/YYYY-MM.log` (quién, cuándo, qué, resultado), tanto desde cPanel como desde WHM.
- WHM permite consultar el log de auditoría de la cuenta abierta. El motor Python se reutiliza desde la instalación Jupiter.

## 0.3.0

- Regenera la caché de uso de disco tras borrar: `DiskUsage/clearcache` + `DiskUsage/buildcache`, con reintentos automáticos mientras cPanel indica que sigue regenerando.
- El botón **Refrescar uso en cPanel** vuelve a leer cuota y desglose tras reconstruir la caché, para reducir pasos manuales con `~/.cpanel/datastore`.
- Amplía la detección de spam (`Junk`, `Bulk`, `Correo no deseado` y variantes) y resuelve carpetas Maildir por GUID también en el análisis general.
- Añade **Seleccionar spam** y **Vaciar spam…** para marcar o confirmar el borrado de todo el spam detectado en la cuenta.
- Pruebas del flujo clear+build, del sondeo `poll` y de alias de carpetas spam.

## 0.2.6

- Continúa el análisis general por lotes, con etapas independientes para archivos y correo, sin el antiguo corte global de 150.000 entradas o 20 segundos. Muestra contadores reales y permite pausar y continuar.
- Recupera el trabajo activo al volver a abrir el plugin y muestra la cuenta analizada. El estado vence una hora después del inicio; la página debe permanecer abierta para avanzar.
- Guarda el inventario fuera del hogar del cliente, con permisos privados, token vinculado a la cuenta, bloqueo entre solicitudes y límites de almacenamiento y resultados. Recorre solo la rama activa para evitar colas enormes de carpetas pendientes.
- Revalida la selección del inventario, las rutas, la retención de respaldos y los identificadores de correo antes de borrar, sin reiniciar el recorrido global. Conserva las confirmaciones de borrado permanente.
- Preserva nombres de archivo no UTF-8 al continuar el recorrido, serializar el inventario y comprobar mensajes Maildir.
- Completó 3.297.409 entradas y 1.294.517 carpetas en una cuenta real con cPanel 138.0 build 19, sin omisiones. Se comprobaron pausa y continuación; no se borraron datos de clientes. La fase de correo no encontró mensajes elegibles en esa cuenta.
- Añade pruebas con archivos y buzones ficticios para continuación, páginas, aislamiento, vencimiento, retención y rechazo de selecciones alteradas. Renueva las capturas de demostración y documenta los límites; la sección de correo por fecha conserva su recorrido anterior.

## 0.2.5

- Detecta Python 3.9+ en rutas del sistema aunque el Python predeterminado sea antiguo, como puede ocurrir en AlmaLinux 8. Conserva la selección al instalar el paquete descargado y muestra un diagnóstico breve si falta una versión compatible.
- Añade una barra de uso por categoría, cargada por separado, y conserva otra para la proyección del ahorro seleccionado. Mide el correo por bloques físicos sin leer mensajes, con un límite de 8 segundos.
- Excluye los contadores virtuales de correo que cPanel inyecta en sus totales. Oculta cualquier desglose inconsistente y mantiene el ocupado/libre confirmado por la cuota.

- Integra el acceso principal con la plantilla oficial de Jupiter: conserva cabecera, barra lateral y navegación de cPanel. Los enlaces antiguos redirigen al nuevo marco.
- Aumenta la letra de tablas, rutas, filtros, formularios y avisos, con tamaños relativos al navegador y distribución adaptable al espacio disponible.
- Oculta los elementos protegidos en la lista; siguen excluidos del ahorro y del borrado.
- Agrupa la papelera de archivos y el spam y la papelera de correo por cuenta, con cantidad, tamaño total y última modificación. Los filtros se aplican a los elementos antes de agrupar.
- Conserva la selección y las validaciones individuales de cada archivo o mensaje, aunque se presenten como un grupo; la confirmación también resume los grupos.
- Añade regresiones de agrupación, instalación del marco y redirección, y renueva las capturas con datos ficticios.

## 0.2.4

- Muestra una ventana con tres puntos animados al analizar la cuenta, consultar la cuota y preparar el correo. No inventa porcentajes cuando aún no se conoce el total.
- Muestra el porcentaje de elementos procesados durante el borrado, con avance al completar cada grupo y conteos separados de eliminados y pendientes.
- Reduce los resultados a un resumen breve. Los errores se agrupan en detalles plegados, con ejemplos limitados y un informe completo descargable.
- Conserva como texto los componentes de la huella de cada archivo. JavaScript redondeaba las fechas en nanosegundos y podía rechazar selecciones válidas como si los archivos hubieran cambiado.
- Añade pruebas que pasan las huellas por JSON de Node/JavaScript y mantienen el rechazo de archivos modificados, además de regresiones para el progreso y los resultados masivos.
- Renueva las capturas con datos ficticios y escenarios de espera, progreso y errores simulados.

## 0.2.3

- Usa archivos `.js` para los módulos del navegador. En cPanel 138, cpsrvd devolvía los archivos `.mjs` como HTML, por lo que el navegador no los ejecutaba y la interfaz quedaba en «Conectando cuenta…».
- Actualiza las importaciones, el instalador, el desinstalador y la demostración local. Conserva los módulos ES sin dependencias de terceros.
- Incluye la declaración de módulos de Node en el paquete y comprueba que toda la cadena de importaciones del navegador esté presente con extensiones compatibles.
- Comprobado en un navegador con sesión real de cPanel 138.0 build 15: cuenta, cuota, análisis, recarga y lista de correo visibles, sin errores JavaScript. No se ejecutaron borrados de clientes.

## 0.2.2

- Acepta `CONTENT_LENGTH` vacío o ausente en solicitudes sin cuerpo. cpsrvd puede enviarlo vacío al abrir el plugin, lo que provocaba el error genérico de conexión en v0.2.1.
- Mantiene el rechazo de longitudes negativas, no numéricas o superiores a 1 MiB.
- Añade regresiones para la apertura HTML con longitud vacía, la consulta de cuota sin la variable y las longitudes inválidas.
- Verificado en un servidor real con cPanel 138.0 build 15: apertura HTML, cuota y listado de correo, además del acceso de compatibilidad. No se ejecutaron borrados en esa validación.

## 0.2.1

- Corrige la conexión LiveAPI que podía añadir `Child failed to make LIVEAPI connection to cPanel` detrás del JSON.
- Usa el módulo oficial de Perl para abrir, consultar y cerrar la sesión; el motor Python usa tuberías privadas y deja de ejecutar los clientes de línea de comandos dentro de LiveAPI.
- Mantiene la comprobación de la función `cct` y un acceso de compatibilidad para la URL de v0.2.0.
- Aclara que Feature Manager muestra **Limpieza de espacio Plugin** y puede seleccionarlo por defecto.
- Añade pruebas del ciclo de conexión, respuestas JSON, errores de API y rechazo de funciones deshabilitadas. El proveedor LiveAPI se simula en estas pruebas.
- Incluye las capturas de demostración en el paquete para conservar los enlaces del README.

## 0.2.0

Primera publicación para pruebas en servidores cPanel/WHM con Jupiter.

- Cuota, uso y espacio libre de la cuenta; estimación inmediata del ahorro y sus porcentajes.
- Selección de candidatos en papelera, logs rotados, respaldos antiguos y spam/papelera de correo.
- Limpieza de correos por cuenta y fecha, con vista previa y confirmación de borrado definitivo.
- Intento de refresco de la caché de uso de disco de cPanel y aviso si el cambio tarda en aparecer.
- Instalador y actualizador descargable, paquete versionado y verificación SHA-256.
- Pruebas automáticas en Linux y publicación de paquetes mediante GitHub Actions.

La integración real con cPanel y Dovecot requiere validación en un servidor de prueba. La integración con WHMCS todavía no está implementada.


