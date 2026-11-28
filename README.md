# Dashboard gerencial de avisos — Equipo 2

## Versión 3.2.0 — Sin scroll y accesible (WCAG 2.1 AA)
**Sin scroll.** En escritorio (ancho > 1100 px y alto ≥ 600 px) cada página cabe completa en la ventana: la cabecera,
la franja del argumento y los KPI usan un alto mínimo y las gráficas se reparten el espacio restante (Plotly se ajusta al
contenedor). La barra lateral también cabe completa: filtros en dos columnas y autores compactos. Las tablas de detalle
se abren como panel flotante. Con zoom alto, en tabletas o en celulares el contenido se reacomoda y se desplaza en
vertical, sin scroll horizontal, como exige el criterio 1.4.10 (Reflow).

**Accesibilidad.**
| Criterio | Qué se hizo |
|---|---|
| 1.4.3 Contraste | Todos los textos ≥ 4,5:1 en modo claro y oscuro. Rojo, ámbar y neutro más oscuros en `theme.py` y `style.css` |
| 1.4.11 Contraste no textual | Barras y líneas semánticas ≥ 3:1 sobre el fondo |
| 1.4.10 Reflow | Sin scroll horizontal hasta 320 px de ancho |
| 1.4.4 / 1.4.12 Texto | Letra mínima de 11 px; lecturas de 12 px; nada se pierde al recortar (se despliega al enfocar) |
| 2.4.1 Saltar bloques | Enlace «Saltar al contenido principal» |
| 2.4.6 / 1.3.1 Estructura | H1 por página, H2 por gráfica, `<nav>`, `<main>`, `<aside>`, tablas con `scope` |
| 2.4.7 Foco visible | Contorno de 3 px en todo elemento interactivo |
| 3.1.1 Idioma | `lang="es"` |
| 4.1.2 Nombre y función | Gráficas como figuras etiquetadas, KPI con lectura completa, página actual anunciada en el menú |

Verificado en Chrome sobre la estructura real de las 10 páginas (con bloques en lugar de las gráficas) en 1280×600,
1366×657, 1440×780, 1536×730, 1920×955 y 2560×1300, más una auditoría de contraste, tamaño de letra, nombres
accesibles, encabezados e idioma en modo claro y oscuro.


## Ajuste visual de mantenimiento — Argumentos 3, 5 y 6
- **Argumento 3:** se conserva la versión aceptada de «Mala asignación»: leyenda horizontal en una sola fila, elevada y a 9 pt; etiquetas de condiciones en una línea y nombre completo en el tooltip. El ajuste de leyenda se aplica después del formato general para conservar sus propiedades.
- **Argumento 5:** marcadores circulares ampliados y etiquetas distribuidas para reducir solapamientos. Se conserva el orden acordado de las gráficas: ranking abajo a la izquierda y relación carga/cumplimiento a la derecha.
- **Argumento 6:** en las dos gráficas de barras apiladas, las cifras se muestran giradas 90° hacia la derecha, en blanco y con fuente reducida a 9 pt. El formato se aplica después del estilo general para que no sea sobrescrito.
- No se modifican datos, conteos, series, cálculos, filtros, clasificaciones ni reglas de negocio.

## Versión 3.1.0 — Conclusión primero y capacidad según la tabla anual del notebook
La historia empieza por la respuesta y luego la sostiene con siete argumentos, de lo general a lo específico.
Cada página de argumento muestra la pregunta, lo que demuestra y enlaces al argumento anterior y al siguiente.

| Orden | Página | Qué demuestra |
|---|---|---|
| — | **Conclusión** (`/conclusion`) | Titular, una cifra por argumento, gráfica de a qué se dedicaron los cierres y recomendaciones |
| 1 | ¿Nos falta personal? (`/capacidad`) | Lo que vence (Objetivo) frente a lo que cerramos (Cierran) y la capacidad operativa (promedio móvil de 5 años) |
| 2 | ¿En qué usamos la capacidad? (`/foco`) | Adelantos frente a cierres tardíos, % resuelto en su año y carga exigible (Atender / Atendidos). Incluye la tabla completa |
| 3 | ¿Atendemos primero lo urgente? (`/priorizacion`) | Uso del plazo por prioridad, prioridad asignada frente al riesgo y momentos de retraso |
| 4 | ¿Cuándo se rompió el desempeño? (`/evolucion`) | Caída del cumplimiento, segmentación del año crítico y evolución del pendiente |
| 5 | ¿Es un problema de unas pocas cuadrillas? (`/cuadrillas`) | Mapa de calor cuadrilla × año, carga frente a cumplimiento y ranking |
| 6 | ¿Qué condiciones fallan y por qué? (`/critico`) | Condición problema del año y de la cuadrilla críticos y plazo asignado frente a días reales |
| 7 | ¿Dónde actuar en la red? (`/territorio`) | Mapa integrado |
| Anexo | Datos atípicos (`/atipicos`) | Registros excluidos y avisos extraños |

### Tabla «Resultados anuales de gestión de avisos»
`annual_management()` en `app.py` replica exactamente el cálculo del notebook `baseViz_avisos.ipynb` (avisos con marca
normal; los abiertos no tienen fecha de cierre). Se verificó que da las mismas cifras de 2011 a 2026. Responde a los filtros.
- **Año objetivo** = año de (fecha de aviso + días de la prioridad).
- **Capacidad operativa** = promedio móvil de 5 años de los cierres (solo años completos, hasta 2022).
- **Cobertura** = cierres ÷ avisos que vencían en los años completos.
- **% resuelto** = (Del año + Anticipos) ÷ Objetivo. **No atendidos** = Atender − Atendidos.


## Versión 3.0.0 — Storytelling de gestión (todas las gráficas rediseñadas)
> Nota: en la 3.1.0 los capítulos se reordenaron como argumentos (ver tabla anterior).
El tablero se reorganizó en seis capítulos. Cada uno responde una pregunta de gestión con una
franja **Pregunta / Hallazgo**. Los títulos de las gráficas son el hallazgo y se recalculan con los filtros.

| Capítulo | Pregunta | Gráficas |
|---|---|---|
| 1 · Evolución y caída (`/evolucion`) | ¿Cómo evolucionó la atención y cuándo cayó el desempeño? | Cumplimiento por año de cierre con el periodo de caída sombreado y las caídas ≥ 15 pts · Segmentación mes a mes del año crítico · Ingresos, cierres y pendiente (en plazo / vencido) al cierre de cada año |
| 2 · Año y zona crítica (`/critico`) | ¿Qué falló en el año y la zona crítica, y por qué? | Mapa de calor cuadrilla × año · Condición problema del año crítico · Condición problema de la cuadrilla crítica · Plazo asignado frente a días reales por condición |
| 3 · ¿Capacidad o gestión? (`/capacidad`) | Con la capacidad actual, ¿estamos mal o hay otras causas? | Cierres por año frente a cumplimiento (con correlación) · Carga de cada cuadrilla frente a su cumplimiento · Ranking de cuadrillas |
| 4 · Organización y prioridades (`/priorizacion`) | ¿Atendemos lo urgente o lo que puede esperar? | Uso del plazo por prioridad (lo urgente frente a lo anticipado) · Cierres del mismo año frente a rezago de años anteriores · Mapa de calor prioridad × año (momentos de retraso) · Prioridad asignada por código problema (mala asignación) |
| 5 · Territorio y red (`/territorio`) | ¿Dónde se concentra el problema? | Mapa integrado (sin cambios) |
| 6 · Datos atípicos (`/atipicos`) | ¿Qué avisos son extraños? | Motivos · Extremos y escasos por año · Días abiertos frente al plazo de cada prioridad · Tabla de los 20 avisos más extraños |

### Definiciones
- **Cuadrilla**: la base no tiene un campo de cuadrilla, así que se usa el **sector operativo** (`Sector`), rotulado con su municipio más frecuente.
- **Año crítico**: el año de cierre con menor % a tiempo entre los años con ≥ 30 cierres. **Periodo de caída**: desde la mayor caída interanual previa hasta el año crítico.
- **Zona crítica**: la cuadrilla con menor % a tiempo entre las que tienen ≥ 25 cierres (el umbral baja automáticamente si se filtra).
- **Condición**: `Textocódproblem` cuando está diligenciado (sistemático desde 2020). Si no lo está, se usa el grupo inferido de `Descripción`, marcado con «≈».
- **Uso del plazo**: días al cierre ÷ días de la prioridad (1× = se agotó el plazo).
- **Origen del cierre**: «Mismo año» si el aviso se cerró el mismo año en que se registró; si no, «Años anteriores» (rezago).
- **Atípico dentro de la base**: días abiertos > Q3 + 1,5·IQR de su prioridad. Los «extremos» y «escasos» siguen fuera de la base, como antes.

### Interacción
- Clic en un año (capítulos 1, 3 y 4): fija el **año en foco** que se segmenta. No filtra los datos.
- Clic en una cuadrilla (mapa de calor, dispersión o ranking): filtra la cuadrilla.
- Clic en una condición: filtra por esa condición. Clic en una caja de prioridad: filtra la prioridad.
- Las rutas anteriores (`/resumen`, `/cumplimiento`, `/pendientes`) redirigen al capítulo equivalente.


Versión visual ajustada a partir de `Dashboard_ENERGY_V2`.

## Versión 2.8.0 — Consolidación de vistas y rediseño de navegación
- Se eliminó la barra superior fija para recuperar espacio vertical de las gráficas.
- El logotipo y la identidad ENERGY se trasladaron a la parte superior de la barra lateral.
- Los filtros globales quedaron debajo del título de cada página; «Restablecer filtros» y el modo claro/oscuro quedaron en la barra lateral.
- Se retiraron de la barra lateral las etiquetas de base activa y fecha de corte.
- La barra lateral ahora se puede ocultar y volver a mostrar desde el botón junto al título de la página.
- **Resumen gerencial**: se retiraron la síntesis ejecutiva, la gráfica anual de abiertos y las pestañas. Los dos indicadores de dona quedan apilados a la izquierda y la evolución mensual ocupa la columna derecha.
- **Cumplimiento y plazos**: se retiró la distribución de tiempos por prioridad y las pestañas. Las dos comparaciones de barras quedan apiladas a la izquierda y la evolución mensual del cumplimiento ocupa la derecha.
- **Pendientes por cumplir**: se retiró la dona de vencimiento y se consolidaron cuatro gráficas en una cuadrícula 2 × 2: antigüedad y tipología a la izquierda; condición registrada y actividad descrita a la derecha. La lectura de gestión y la tabla de textos originales se conservan en un bloque desplegable.
- **Territorio y red**: se retiraron las gráficas de líneas y departamentos y sus pestañas; el mapa integrado queda como visualización principal.
- Los filtros se mantienen fuera del contenido dinámico para evitar ciclos de callbacks de Dash y conservar su estado al cambiar de página.

## Versión 2.7.0 — Storytelling de gestión y análisis descriptivo
- Las curvas mensuales de avisos recibidos/cerrados resaltan el máximo y el mínimo de cada serie: estrella para máximo y triángulo para mínimo.
- La evolución mensual del cumplimiento resalta el mejor y el peor mes, manteniendo los colores de cumplimiento y la meta del 80 %.
- Se incorporó una vista **Condiciones y actividades** en Cumplimiento y plazos, con distribución de `Textocódproblem` y agrupaciones exploratorias de `Descripción`.
- Se incorporó una vista **Condiciones del backlog** en Pendientes por cumplir, con los mismos análisis restringidos a avisos abiertos, hallazgos calculados con los filtros vigentes y una tabla de consulta del texto original.
- Los clics en las categorías de condición y actividad aplican filtros globales y muestran sus chips; los filtros existentes se mantienen.
- `Textocódproblem` se presenta únicamente entre registros con código diligenciado. Su cobertura se muestra junto a la gráfica para evitar interpretar los faltantes como una categoría de problema.
- La agrupación de `Descripción` es exploratoria, mutuamente excluyente y basada en reglas de palabras clave. El texto original no se modifica. Estas agrupaciones no demuestran causas de demora.
- Se conserva el diseño ENERGY, navegación, mapa integrado, filtros globales, modo claro/oscuro y configuración de Render.

## Versión 2.6.1 — Corrección de gráficas
- Las gráficas no se dibujaban en su sitio con Dash 4: `dcc.Graph` genera `div` intermedios y el CSS les forzaba `height: 100%`. Ahora cada gráfica va en un contenedor propio (`.chart-graph`) y se ajusta a él con posición absoluta.
- El botón de modo oscuro muestra texto («Modo oscuro» / «Modo claro») en lugar de un símbolo.

## Versión 2.6.0 — Rediseño UX/UI
- **Barra superior**: el logo queda a la izquierda y los filtros (Año, Tipo, Departamento, Prioridad), «Restablecer» y el interruptor de modo claro/oscuro a la derecha. La barra lateral queda solo con navegación y autores. En pantallas de menos de 1100 px los filtros se pliegan en un botón «Filtros».
- **Dos gráficas por pantalla, sin scroll**: cada vista ocupa el alto del navegador (`100vh − barra superior`) y reparte el espacio con CSS flex/grid. Las gráficas ya no tienen alto fijo en píxeles (`base_layout` usa `height=None`). Las páginas con más de dos gráficas se dividen en pestañas (`view_tabs`); la pestaña activa se conserva al cambiar filtros.
- **Modo oscuro**: tokens de color en `assets/style.css` (`:root` y `[data-theme="dark"]`) y re-coloreado de las gráficas con `theme.themed_figure`, usando la misma gama azul de la marca. La preferencia se guarda en el navegador y, en la primera visita, sigue la del sistema operativo.
- Encabezado compacto: el texto de contexto pasó a un icono ⓘ y los filtros activos se muestran como chips.
- Se integró la guía del mapa en `assets/style.css` (estaba en un `style.css` de la raíz que Dash no sirve; ese archivo se eliminó).

## Cambios de esta versión
- La página **Inicio** reutiliza el diseño corporativo de referencia: hero azul, ficha corporativa y bloques de paleta de colores.
- La barra lateral conserva la identidad ENERGY, la navegación vertical, el fondo azul oscuro y los autores; en la versión 2.8.0 también contiene las acciones globales.
- Filtros globales debajo del título de cada página: **Año**, **Tipo de aviso**, **Departamento** y **Prioridad**. Además, los clics sobre las gráficas filtran por estado, tiempo frente al plazo, situación del pendiente, antigüedad y línea de transmisión.
- Se incorporan nuevamente los autores mostrados en la referencia: Mauricio Guerrero y Daniel Rodriguez.
- `theme.py` y la hoja de estilos `assets/style.css` se toman de la versión de referencia para mantener una única paleta institucional.
- Las visualizaciones del nuevo dashboard utilizan los colores semánticos e institucionales definidos en `theme.py`; los indicadores de cumplimiento, atraso y pendientes mantienen colores diferenciados.

## Secciones analíticas
Inicio y seis capítulos de storytelling (ver versión 3.0.0).

## Ejecución
```bash
pip install -r requirements.txt
python app.py
```
Abrir `http://127.0.0.1:8050/`.

## Datos y alcance
- Base: `data/avisos.csv`.
- Filtro de alcance: `marca = normal`.
- Los avisos abiertos tienen fecha de corte registrada 06-may-2023; no debe interpretarse como fecha real de cierre.
- Los KPI y gráficos analíticos están en `app.py`; la página de inicio de referencia está en `home.py`; la paleta central está en `theme.py`.


## Ajustes de legibilidad — versión 1.2
- Se aumentó el tamaño de títulos, etiquetas, leyendas, ejes y cifras destacadas de las gráficas.
- Los gráficos de dona del resumen gerencial muestran etiquetas y porcentajes con mayor tamaño.
- El gráfico anual compara categorías excluyentes: avisos cerrados frente a avisos abiertos al corte, con valores visibles sobre las barras.
- Se reemplazó el término "cohorte" por una explicación directa: los avisos recibidos en un mes y los cerrados en ese mes no necesariamente son los mismos avisos.

## Ajuste puntual — versión 1.3
La gráfica «Volumen histórico y pendientes actuales por año de aviso» se rediseñó para seguir el estilo de «Comparación del volumen de avisos cerrados y abiertos por tipo»:
- barras agrupadas por año, con azul para cerrados y rojo para abiertos;
- etiquetas numéricas visibles encima de todas las barras, incluidos los valores cero;
- mayor espacio superior para evitar que las etiquetas queden cortadas;
- leyenda y ejes con la tipografía general del dashboard.

## Versión 1.4 — réplica del estilo de barras agrupadas ENERGY
La gráfica anual ahora reutiliza el patrón técnico de `make_grouped_type_status()` del dashboard ENERGY:
- construcción con `plotly.express.bar`;
- `barmode="group"` y orden fijo de estados Cerrado/Abierto;
- paleta `STATUS_COLORS` del tema original;
- barras con esquinas redondeadas (`cornerradius=7`);
- etiquetas numéricas fuera de las barras y sin recorte;
- leyenda horizontal, márgenes y separación entre barras equivalentes al gráfico de referencia;
- eje Y sin etiquetas numéricas, para conservar el estilo del gráfico original.
Se mantienen todos los años disponibles en la base y se muestran ambas categorías por año, incluso si una de ellas tiene valor cero.

## Versión 1.5 — ajustes de la sección Cumplimiento y plazos
- Se ajustó la gráfica de cumplimiento a tiempo por prioridad para utilizar la escala semántica institucional (rojo, ámbar y verde), con barras redondeadas y etiquetas de porcentaje más legibles.
- Se ajustó la gráfica de proporción de avisos cerrados atrasados por tipo a la escala semántica institucional (verde, ámbar y rojo), con barras horizontales redondeadas y etiquetas porcentuales.
- Se eliminó de esta sección la gráfica «Evolución mensual: avisos recibidos frente a avisos cerrados», que permanece en Resumen gerencial.
- La gráfica «Evolución mensual del cumplimiento de avisos cerrados» ahora ocupa el ancho completo disponible. Se aumentó su altura, grosor de línea y tamaño de marcadores; se mejoraron los ejes, la información emergente y la referencia de meta del 100%.

## Versión 1.6 — paleta y presentación de Pendientes por cumplir
- «Situación de cumplimiento de los pendientes»: se fijaron los colores semánticos de la paleta ENERGY desde `theme.py`: verde para dentro del plazo, rojo para vencido y ámbar para sin clasificación. Se amplió la lectura de las etiquetas.
- «Antigüedad de los avisos abiertos»: se sustituyó el gradiente genérico por colores de la paleta ENERGY ordenados por antigüedad (azules, ámbar, rojo y azul profundo). Se redondearon los bordes superiores de las barras y se mejoraron las etiquetas numéricas.
- «Pendientes por tipo de aviso y situación frente al plazo»: se fijó el mismo mapeo semántico verde/rojo/ámbar y el orden de las situaciones, para mantener consistencia con la gráfica de dona.

## Versión 1.7 — Territorio y tipologías
- El mapa amplía su altura y utiliza límites departamentales de Colombia como capa base; añade marcadores para las capitales departamentales y para los municipios con coordenadas en la base del proyecto.
- Los puntos municipales se dimensionan según el volumen de avisos y se colorean según el porcentaje pendiente (verde, ámbar y rojo).
- La capa GeoJSON departamental MGN 2025 se obtiene desde el repositorio público `ytolosa/mapas-colombia`, que declara derivar sus divisiones político-administrativas del Marco Geoestadístico Nacional del DANE. Se descarga al solicitar el mapa y queda en caché durante la ejecución. Si no hay conexión, el mapa conserva los puntos y capitales sobre la vista geográfica de Plotly, pero no dibuja los límites departamentales.
- La gráfica de departamentos usa rojo para pendientes y ámbar para cierres atrasados, con bordes redondeados.
- Se eliminó de esta sección «Pendientes por tipo de aviso y situación», porque la comparación por tipo ya está disponible en «Pendientes por cumplir».
- La tabla «Municipios con mayor acumulación pendiente» ahora ocupa todo el ancho disponible, con columnas distribuidas y tipografía ampliada.

Fuente cartográfica de referencia: https://github.com/ytolosa/mapas-colombia (archivos GeoJSON derivados de MGN 2025 del DANE).

## Versión 1.8 — ampliación del mapa territorial
- Se ocultó la leyenda de capas («Municipios analizados» y «Capitales departamentales») para recuperar espacio visual. Las dos capas siguen activas: los municipios continúan representados por círculos y las capitales por estrellas con sus etiquetas; sus datos se consultan al pasar el cursor.
- Se amplió la altura del mapa a 620 px y se extendió el dominio geográfico para aprovechar mejor el marco de la tarjeta.
- Se ajustó el encuadre y la escala de la proyección; se reservó únicamente el espacio lateral necesario para la escala de porcentaje pendiente.

## Versión 1.9 — mapa topográfico y altura compacta
- Se sustituyó el mapa Plotly por un mapa interactivo Leaflet/Folium embebido en la tarjeta existente; no se amplía el marco exterior.
- La vista inicial utiliza Esri World Topographic Map, que incluye relieve sombreado, rasgos fisiográficos, hidrografía, carreteras y caminos. Se incorpora OpenStreetMap como mapa base alternativo para revisar calles y caminos.
- Se conservan los límites departamentales, círculos de municipios analizados (tamaño por volumen y color por porcentaje pendiente) y estrellas de capitales departamentales.
- Se redujo la altura de la gráfica de departamentos y se fijó una altura uniforme de 460 px para las dos tarjetas de la fila; el mapa ocupa 370 px dentro de su tarjeta.
- Las capas base requieren conexión a internet. La cartografía de relieve y carreteras es contextual y no certifica transitabilidad, cierres, estado de la vía ni tiempos reales de acceso. Para análisis logístico de detalle se requiere contrastar con información vial oficial y actualizada de INVIAS/autoridades territoriales.

## Versión 1.9.1 — corrección de carga de la sección Territorio
- Se retiró el atributo `loading` del componente `html.Iframe`, para evitar que una versión de Dash que no lo soporte provoque un error de callback al construir la página.
- Se conserva el mapa Folium/Leaflet, sus capas topográficas, las vías, los municipios analizados, las capitales y la altura compacta de las tarjetas.
- Se validó la sintaxis de todos los archivos Python.

## Versión 1.10 — jerarquía visual del mapa y ranking territorial
- Capitales departamentales: se sustituyeron los iconos de estrella por un punto azul pequeño acompañado del nombre de la capital.
- Municipios analizados: se amplió la escala no lineal de los círculos según el número de avisos distintos por municipio. La escala utiliza 4 px para un aviso y puede alcanzar 18 px para los mayores volúmenes, manteniendo el color asociado al porcentaje pendiente.
- Texto de apoyo del mapa: se retiró la referencia a las estrellas.
- Departamentos con mayor concentración: se excluyeron etiquetas vacías, «Sin dato» y equivalentes; se ordenaron los departamentos por volumen combinado de pendientes y cierres atrasados, de mayor a menor.

## Versión 1.11 — tabla compacta y autores
- Se redujeron tamaño de fuente, interlineado y padding vertical de encabezados y filas de la tabla «Municipios con mayor acumulación pendiente». Se conservan las 15 filas y las cinco columnas; no se elimina información.
- Se añadieron a la barra lateral los autores Juan Bojacá (iniciales JB) y Andres Nova (iniciales AN), conservando los autores existentes.

## Versión 1.12 — KPI en una sola fila
- Se modificó exclusivamente la distribución de los KPI de las secciones Resumen Gerencial, Cumplimiento y plazos, y Territorio y tipos.
- En pantallas de escritorio, los seis indicadores se presentan en una sola fila.
- Se compactaron rellenos, tipografía y separación para que las tarjetas aprovechen el ancho disponible sin desbordarse.
- En tabletas y móviles se conserva una distribución adaptable de tres, dos o una columna para evitar tarjetas ilegibles.
- No se modificaron cálculos, indicadores, filtros ni visualizaciones.

## Versión 1.13 — ajustes de visualización de cumplimiento
- Las gráficas «Distribución real de tiempos de atención (Días abierto) según Prioridad» y «Evolución histórica del porcentaje de cumplimiento mensual» se presentan en una misma fila en pantallas de escritorio, con ancho equilibrado y altura de visualización de 390 px. En móviles se apilan para conservar la legibilidad.
- La etiqueta «Umbral esperado: 80%» se separó de la línea punteada y de las etiquetas numéricas de las barras.
- En el anillo de situación de pendientes se excluyen las categorías con cero registros; los colores se asignan por categoría para mantener su significado.
- No se modificaron los cálculos de cumplimiento, tiempos, conteos ni filtros.

## Versión 1.14 — recuperación de calidad visual en cumplimiento
- Las gráficas «Distribución real de tiempos de atención (Días abierto) según Prioridad» y «Evolución histórica del porcentaje de cumplimiento mensual» vuelven a mostrarse en filas independientes y a ancho completo, como antes del ajuste de dos columnas.
- Se redujo moderadamente la altura de la primera gráfica de 390 a 350 px y de la segunda de 390 a 320 px. Se conserva el ancho de visualización para no comprimir las cajas, puntos, ejes ni etiquetas.
- Se mantienen los demás ajustes de la versión 1.13.

## Versión 2.0 — correcciones de consistencia y mapa de la red de transmisión

### Correcciones
- **Meta única de cumplimiento (80 %)**: la constante `META_SLA` en `app.py` se usa en KPI, barras por prioridad, atraso por tipo (máximo tolerable 20 %), evolución mensual, ranking de líneas y mapa. Antes la evolución mensual usaba 100 %.
- **Color semántico consistente** con una sola función (`sla_color`): verde ≥ 80 %, ámbar 60–79,9 %, rojo < 60 %. «A tiempo» es verde en todas las páginas (antes era azul en el Resumen) y «Cerrados» ya no usa verde en la curva mensual.
- Las prioridades (boxplot) y la antigüedad de pendientes usan escalas ordinales azules (más oscuro = más urgente / más antiguo) en lugar de ámbar y rojo, que quedan reservados para estados de alerta.
- **KPI propios por página**: Resumen conserva los globales; Cumplimiento muestra cumplimiento de prioridades urgentes y de largo plazo, cierres atrasados y tipo más rezagado; Territorio muestra líneas bajo la meta, cumplimiento por CTE (Centro y Suroccidente), torres con vencidos y departamento más crítico. Los KPI de cumplimiento indican la distancia a la meta en puntos.
- **Contexto visible en cada página**: periodo, fecha de corte, criterio `marca = normal` y meta.
- **2023 marcado como año parcial** (avisos hasta mayo) en el gráfico anual y en el filtro de año.
- **Mapa municipal**: el popup separaba mal los conteos (sumaba atrasados abiertos y cerrados bajo «Cerrados atrasados»); ahora muestra pendientes, vencidos y cerrados atrasados por separado. El encuadre se ajusta a los datos y no a todo el país, y las capitales se dibujan solo para los departamentos presentes.

### Mapa de la red de transmisión (página «Territorio y red»)
- Cada una de las 40 líneas se dibuja uniendo, en orden de numeración, las torres que registran avisos (T4 → 4, T120-V → 120). Es un trazado aproximado, no el trazado oficial.
- Color de la línea: cumplimiento de sus cierres frente a la meta; gris si tiene menos de 10 cierres (no evaluable).
- Grosor: avisos pendientes de la línea.
- Puntos rojos: torres con pendientes vencidos (capa activable). Capa opcional con todas las torres con avisos.
- El ranking «líneas de menor cumplimiento» es clicable: al seleccionar una línea se filtra todo el tablero, incluidos los mapas.
- Hallazgo con la base completa: ninguna de las 33 líneas evaluables alcanza la meta del 80 %.

## Versión 2.1 — mapa territorial integrado
- Se incorporó `integrated_map(d)` para reunir en un solo mapa las capas de las antiguas funciones `network_map(d)` y `geo_map(d)`.
- Capas disponibles: líneas de transmisión coloreadas por cumplimiento; torres con pendientes vencidos; todas las torres con avisos (desactivada inicialmente); municipios con volumen y porcentaje pendiente; capitales departamentales; límites departamentales y fondos cartográficos.
- Los tooltips y ventanas emergentes conservan métricas de línea, torre y municipio. El control de capas permite activar o desactivar grupos para evitar saturación visual.
- La sección Territorio y red muestra un solo mapa integrado a ancho completo. Las gráficas de cumplimiento por línea y acumulación departamental se ubican juntas debajo del mapa, seguidas por la tabla de municipios.
- Se conserva el trazado aproximado de líneas según la numeración de las torres; no debe interpretarse como geometría oficial de la infraestructura.

## Versión 2.2 — detalle municipal y optimización visual
- Los popups municipales amplían los indicadores de gestión: avisos totales, cerrados, pendientes, vencidos, pendientes dentro del plazo, cierres a tiempo y tardíos, porcentaje de pendientes, porcentaje de cierres a tiempo, antigüedad mediana y máxima de pendientes, tiempo mediano de cierre, líneas, torres, tipo y prioridad predominantes y CTE.
- El mapa integrado reduce su altura de 520 a 450 px.
- La gráfica de cumplimiento por línea reduce su altura de 440 a 350 px y la gráfica departamental de 370 a 320 px, manteniendo la tipografía y las etiquetas.
- Los títulos identifican el contenido de cada visualización; los resultados y conclusiones se trasladan a los textos descriptivos inferiores.
- Se elimina la tabla Top 15 de municipios prioritarios de la sección Territorio y red.

## Versión 2.3.0 — ventanas de gestión para torres y municipios
- Se consolidan los marcadores de torres en una sola capa visible y un único filtro: **Torres · gestión total**. Se eliminan las capas duplicadas de torres vencidas y todas las torres.
- Cada torre presenta una ficha única con línea, municipio, departamento, avisos totales, cerrados, pendientes, pendientes dentro del plazo, vencidos, cierres a tiempo y atrasados, cumplimiento, antigüedad mediana y máxima de pendientes, tiempo mediano de cierre, tipo y prioridad predominantes y CTE.
- La ficha municipal ampliada pasa a mostrarse en el tooltip de consulta directa, en lugar de dejar los indicadores completos únicamente en una ventana emergente de clic.
- La estructura de agregación de torres se valida contra la base `avisos.csv`; se compila `app.py` sin errores de sintaxis.

## Versión 2.3.1 — posición uniforme de fichas en el mapa
- Las fichas de líneas, torres y municipios se muestran a la derecha del elemento consultado, con un desplazamiento uniforme.
- Se incorpora un estilo común de lectura: fondo blanco, ancho controlado, texto ajustable y desplazamiento interno para contenidos extensos.
- Se agrega un ajuste automático del encuadre del mapa cuando una ficha se aproxima a los bordes, para mantenerla dentro del área visible.
- Se conserva el contenido y la lógica de los indicadores de gestión de cada ficha.

## Versión 2.3.2 — corrección del mapa en blanco

Se corrigió el orden de ejecución del JavaScript de posicionamiento de las fichas emergentes. El evento `tooltipopen` ahora se registra de forma diferida, una vez que Folium/Leaflet ha creado el objeto del mapa. En la versión anterior, el código podía intentar ejecutar `map.on(...)` antes de que existiera la variable del mapa y detener la inicialización, dejando visible únicamente la leyenda.

Se mantienen las fichas orientadas a la derecha para líneas, torres y municipios, con ajuste automático para mantenerlas dentro del área visible.

Antes de publicar, ejecutar localmente y comprobar que carguen las teselas, líneas, torres y municipios. La verificación de esta entrega incluye compilación sintáctica de Python y comprobación del orden del JavaScript generado en una instancia Folium mínima; el entorno de revisión no dispone de Dash para levantar el tablero completo.

## Versión 2.4.0 — etiquetas sin superposición y mapa con lectura filtrable

### Línea de meta sin tapar etiquetas
- Nueva regla común `labels_clear_of_meta()`: si una barra termina justo antes de la meta, su etiqueta exterior quedaría cruzada por la línea punteada. En ese caso la cifra se escribe dentro de la barra, en blanco. Si la barra es muy corta, se escribe justo después de la línea. Ejemplo: «Seis años · 74,8 %» en el cumplimiento por prioridad.
- El rótulo «Meta 80 %» se ubica fuera del área de datos (`meta_label_outside()`), en el margen derecho de las gráficas verticales y en el margen superior de las horizontales, para que no tape barras ni puntos.
- La línea de meta se dibuja detrás de las barras (`layer="below"`).
- Se aplica a: cumplimiento por prioridad, atraso por tipo (máximo tolerable 20 %), cumplimiento por línea y evolución mensual.

### Mapa integrado: leyenda interactiva
- La leyenda fija se reemplaza por el panel **«Filtrar la lectura del mapa»**, dentro del mapa. Cada categoría es una casilla que muestra u oculta sus elementos, sin recargar el tablero:
  - Líneas: crítica (< 60 %), en riesgo (60–79,9 %), cumple (≥ 80 %), no evaluable (< 10 cierres).
  - Torres: con pendientes vencidos, con pendientes no vencidos, sin pendientes.
  - Municipios: alto (≥ 67 % pendiente), medio (34–66 %), bajo (≤ 33 %).
  - Referencias: capitales y límites departamentales.
- Cada categoría muestra cuántos elementos tiene con los filtros vigentes; las vacías aparecen atenuadas.
- Vistas rápidas: «Ver todo», «Solo lo crítico» (solo lo rojo y las referencias) y «Ocultar todo». Cada familia tiene una casilla general.
- El panel se puede plegar. En pantallas angostas inicia plegado. En escritorio, el encuadre inicial deja libre la franja que ocupa el panel.
- Orden de dibujo: municipios al fondo, luego líneas y torres encima, para que los círculos municipales no tapen la red. Dentro de cada familia, lo crítico queda encima.
- El control de capas de Leaflet (arriba a la derecha) queda solo para elegir el fondo: relieve y vías, fondo claro o calles.
- Altura del mapa: 560 px (antes 450 px), para alojar el panel.

### Guía «¿Cómo leer este mapa?»
- Bloque desplegable sobre el mapa, con cuatro tarjetas en lenguaje sencillo: líneas, torres, municipios y cómo usar el panel. Incluye un ejemplo de lectura.

Verificación: compilación de Python, ejecución de `integrated_map()` sobre `avisos.csv` con bibliotecas simuladas (40 líneas: 28 críticas, 5 en riesgo, 0 cumplen, 7 no evaluables; 1.430 torres; 149 municipios) y prueba del panel en Chrome sin interfaz con un Leaflet simulado. El entorno de revisión no tiene Dash, Plotly ni Folium, así que antes de publicar hay que levantar el tablero localmente y revisarlo a simple vista.

## Versión 2.4.1 — ajustes de la línea de meta y escala de tiempos
- **Rótulo de la meta en «Cumplimiento por prioridad»**: «Meta 80 %» se ubica justo encima de la línea punteada, sobre la última barra, y ya no en el margen derecho. Si la última barra superara la meta, el rótulo pasa sobre la primera barra (`meta_label_above_line()`).
- **Línea de meta por encima de las barras** (`meta_line()`): la línea se dibuja sobre las barras en cumplimiento por prioridad, atraso por tipo, cumplimiento por línea y evolución mensual. Un trazo blanco debajo de la línea punteada la hace visible sobre cualquier color de barra.
- **«Distribución real de tiempos de atención según prioridad»**: la escala ya no se corta en el percentil 95. Ahora llega hasta el caso más largo (+4 %), de modo que las cajas de Tres años y Seis años (hasta unos 3.700 días) se ven completas, con bigotes y puntos atípicos. La altura pasa de 350 a 380 px y las marcas del eje van cada 500 días.

## Versión 2.4.2 — etiquetas dentro del recuadro y sin iconos
- **«Acumulación de pendientes y cierres tardíos por departamento»**: el eje X se fija desde 0 hasta el total máximo (+6 %). Antes el rango automático podía empezar en negativo, lo que separaba los nombres de sus barras y los sacaba del recuadro.
- Nueva función `left_margin_for()`: calcula el margen izquierdo según el nombre más largo del eje. Se aplica a departamentos, atraso por tipo y cumplimiento por línea.
- Se retiraron los iconos y símbolos decorativos: 💡 y 🔎 del aviso de filtros, ↺ de «Restablecer filtros», ☰ del botón «Filtros» en el celular y ▴/▾ del panel del mapa, donde ahora dice «ocultar» o «mostrar».

## Versión 2.5.0 — hallazgos en «Pendientes por cumplir»
- Nueva función `pending_findings()`: calcula los hallazgos del backlog con los filtros vigentes y los muestra como en las demás páginas (título con el hallazgo y texto de análisis bajo cada gráfica).
  - **Situación de los pendientes**: vencidos frente al total, atraso mediano y máximo sobre el plazo, y prioridad que más aporta vencidos.
  - **Envejecimiento**: el título indica el % de pendientes con más de un año abierto. El texto da el grupo más numeroso, los avisos con más de 4 años y cómo cambia la proporción vencida con la antigüedad (solo si la diferencia es relevante).
  - **Tipología**: el título indica los dos tipos que concentran el backlog. El texto da el tipo con más vencidos y los tipos pequeños con mayoría vencida (cierres puntuales).
- Nueva tarjeta **«Síntesis del backlog para la toma de decisiones»** (magnitud, envejecimiento y prioridad de intervención), con el mismo formato del Resumen gerencial.
- Las frases se ajustan a cada filtro: sin datos, solo vencidos, solo dentro del plazo, etc. Se omiten las cláusulas con cero casos. Se probaron 48 combinaciones de filtros sin errores.

## Versión 2.5.1 — hallazgos en el «Resumen gerencial»
- Nueva función `summary_findings()`: análisis bajo cada gráfica, calculado con los filtros vigentes.
  - **Estado de los avisos**: cerrados frente a abiertos (y vencidos), y en qué año la tasa de cierre por año de aviso baja de la meta.
  - **Cumplimiento de cierres**: cierres fuera de plazo, mejor y peor año de cierre (años con 30 cierres o más) y cuántos años alcanzan la meta.
  - **Ritmo mensual**: el título pasa a ser un hallazgo (ingresos promedio frente a cierres promedio por mes). El texto da los meses con más ingresos que cierres, el mayor pico y cuántos avisos se cerraron ese mes, y el balance de los últimos 12 meses. El balance se omite si hay un filtro de estado activo, porque no sería representativo.
  - **Abiertos por año**: qué parte de los abiertos proviene de los tres años más recientes y cuántos quedan de años anteriores.
- La «Síntesis ejecutiva» usa el mismo formato que en Pendientes (etiqueta en negrita, sin viñeta duplicada) y suma el punto «Ritmo de atención».
- Se probaron 75 combinaciones de filtros sin errores.


## Versión 2.8.9
- La ficha corporativa y el código QR comparten altura y la ficha muestra sus cinco campos sin desplazamiento interno.
- El Sankey reduce su altura intrínseca a 440 px, con nodos y tipografía ligeramente más compactos para permanecer dentro de su tarjeta.


## Versión 2.8.10
- Se añade separación uniforme entre la bienvenida, la ficha corporativa, el QR y la fotografía de Inicio.
- Se aumenta la altura disponible para la fotografía de torres.
- El Sankey reduce su altura intrínseca a 420 px y sus márgenes internos a 4 px para aprovechar mejor el marco y evitar el recorte superior.


## Versión 2.8.11
- Ajuste específico del Sankey de Pendientes: la figura Plotly pasa de 420 a 530 px y ocupa la altura disponible de la tarjeta de dos filas.
- Se amplía el rango vertical de posicionamiento de nodos (con márgenes de seguridad), se reduce el padding entre nodos y se reserva espacio explícito para título y resumen.
- Se mantienen intactos los registros, agrupaciones, enlaces y valores del flujo.
