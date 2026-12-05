# Campo, ciudad y agua

**#30DayMapChallenge · 09 Urban/Rural · México**

Mapa bivariado de ruralidad demográfica y vulnerabilidad municipal de asentamientos humanos a inundaciones. Fuentes reales descargadas y cruzadas el **9 de noviembre de 2026 (hora de Ciudad de México)**. El proyecto incluye datos, código, resultados PNG/SVG y auditoría; no contiene datos sintéticos.

## Resultado

El cruce por clave geoestadística cubre los **2,469 municipios/demarcaciones de 2020**, sin duplicados, sin claves faltantes y sin imputaciones de vulnerabilidad. El total censal reconciliado es de **126,014,024 personas**.

| Población en localidades menores de 2,500 habitantes | Municipios del grupo | Con vulnerabilidad alta/muy alta | Proporción |
|---|---:|---:|---:|
| Menos del 25 % | 623 | 175 | 28.1 % |
| Del 25 al 75 %, incluidos ambos límites | 891 | 240 | 26.9 % |
| Más del 75 % | 955 | 433 | 45.3 % |

La diferencia entre los grupos extremos es **17.25 puntos porcentuales**. Es una asociación descriptiva, sin ajuste por geografía, exposición o condiciones socioeconómicas. El grupo intermedio está por debajo del primero: no debe describirse como un aumento estrictamente monotónico. Spearman entre el porcentaje demográfico y el índice continuo de vulnerabilidad publicado: **0.1941**, asociación positiva débil. No se realizan pruebas causales ni se interpretan p-valores como evidencia nacional independiente de la estructura espacial.

Los 848 municipios en clases alta o muy alta no equivalen a 848 comunidades ni a un conteo de habitantes afectados. Tampoco se comparan pérdidas absolutas ni monetarias. Un municipio pequeño y uno grande pesan igual en las barras.

**La lámina final no lleva panel analítico.** Se omitieron las barras comparativas, la cobertura y los demás datos sidebar para dejar solo mapa, leyenda y atribución; las cifras anteriores viven en `data/processed/auditoria_inundaciones.json` y `outputs/comparacion_ruralidad.csv`, no en la imagen.

## Ejecutar

Vía verificada: el entorno `uv` de la raíz del repositorio ya incluye las dependencias (`geopandas`, `matplotlib`, `scipy`, `pyarrow`, `requests`). Desde la raíz:

```bash
uv run --locked python day09/campo_ciudad_agua/run.py
```

`requirements.txt` registra las versiones exactas usadas originalmente para un entorno aislado; con `pip install -r requirements.txt` en un venv propio también debería funcionar, pero requiere un índice de PyPI que sirva esas versiones.

Las fuentes originales incluidas permiten regenerar los productos sin volver a descargarlas. `scripts/descargar.py` descarga únicamente archivos ausentes. Si un proveedor cambia el universo o el esquema, el proceso se detiene en lugar de completar con datos inventados. El conteo esperado se fija a esta edición de 2,469 municipios.

## Estructura

- `run.py`: ejecuta descarga/cache, preparación/auditoría y render.
- `scripts/descargar.py`: fuentes oficiales INEGI, CENAPRED e INECC.
- `scripts/ruralidad.py`: suma censal y cálculo demográfico.
- `scripts/preparar.py`: cruces uno-a-uno, reparación de geometrías y comparaciones.
- `scripts/dibujar.py`: lámina mínima (mapa, leyenda y atribución; sin panel analítico) y exportación PNG/SVG.
- `data/raw/`: originales usados y metadatos.
- `data/processed/municipios_inundaciones_ruralidad_2020.csv`: dataset sin geometría.
- `data/processed/municipios_inundaciones_ruralidad_2020.parquet`: GeoParquet EPSG:4326.
- `data/processed/auditoria_inundaciones.json`: controles de cobertura y resultados completos.
- `outputs/comparacion_ruralidad.csv`: tabla del cruce por grupos (soporte; no se dibuja en la lámina).
- `outputs/campo_ciudad_agua.png`: 3740 × 2200 px.
- `outputs/campo_ciudad_agua.svg`: vector editable con texto conservado.
- `FUENTES.json`: registro de fuentes, unidades y limitaciones.
- `SHA256SUMS.txt`: hashes de los insumos y productos incluidos.

## Fuentes y versiones

**Población:** INEGI, Censo de Población y Vivienda 2020, Principales resultados por localidad (ITER), ZIP nacional.

https://www.inegi.org.mx/contenidos/programas/ccpv/2020/datosabiertos/iter/iter_00_cpv2020_csv.zip

**Geometría:** INEGI, Marco Geoestadístico Municipal 2020, publicado por CENAPRED. Consulta por IDs completos, transformación de salida EPSG:4326 y simplificación del servicio `maxAllowableOffset=0.003` grados. Esta simplificación es visual: no se calculan áreas expuestas ni superficies municipales.

https://anr.cenapred.unam.mx/server/rest/services/INEGI/Marco_Geoestad%C3%ADstico_Municipios_2020/FeatureServer/7

**Vulnerabilidad:** INECC, ANVCC, capa `geonode:vulnerabilidad_inundacion_completa`. Se usa el campo **`clase_vulnerabilidad_actual`** y se conserva el valor continuo `vulnerabilidad_actual` para la descripción estadística. Se recuperaron 2,469 registros y el propio WFS confirmó `numberMatched=2469` y `numberReturned=2469`.

https://atlasvulnerabilidad.inecc.gob.mx/api/v2/resources/1

https://atlasvulnerabilidad.inecc.gob.mx/geoserver/ows

Los metadatos ubican esta capa en la categoría **Población (2023)**, con publicación el 3 de septiembre de 2024 y última actualización el 26 de septiembre de 2024. Estas fechas no demuestran que todos sus insumos sean de 2023 o 2024. «Actual» es el nombre del campo de evaluación, **no una medición de daños en 2026**. No se utilizan escenarios futuros. El portal anuncia revisión metodológica y limitaciones temporales. Se incluye copia de los metadatos: no debe confundirse esta edición descargada con una futura revisión.

**Corrección respecto del planteamiento anterior:** la capa `SEA/MAP_vulnerabilidad/MapServer/0` contiene 1,448 registros y no cubre todo el universo censal. Este mapa **no la utiliza**. Se descubrió y descargó la capa completa del portal actual; no se rellenó el resto con vulnerabilidad cero.

## Método

Para cada municipio:

`poblacion_lt2500 = poblacion_total_municipal - suma_poblacion_localidades_ge2500`

`pct_rural = 100 * poblacion_lt2500 / poblacion_total_municipal`

Las filas de totales estatales/nacionales no se agregan como localidades. El cálculo excluye `LOC=0000` de la suma de localidades y también excluye `9998/9999`, agregados por confidencialidad. Usar el residual conserva la población de las pequeñas localidades agrupadas. Se comprueba que el resultado esté entre cero y el total municipal.

Es una **proxy por tamaño de localidad**. No aplica la excepción de cabeceras municipales pequeñas ni sustituye la clasificación geoestadística oficial. El nombre interno heredado `poblacion_rural` significa en esta edición población en localidades menores de 2,500 habitantes. Los encabezados visibles explicitan la definición operacional.

El cruce utiliza `cvegeo` de cinco caracteres, conservando ceros iniciales. Los conjuntos de claves de las tres fuentes coinciden exactamente. No se hizo ningún cruce por nombre ni interpolación de límites históricos.

Para el mapa se agrupan las cinco clases **publicadas** del INECC:

| Clases originales | Fila de la leyenda |
|---|---|
| Muy bajo / Bajo | Muy baja / baja |
| Medio | Media |
| Alto / Muy alto | Alta / muy alta |

No se calculan nuevos umbrales del índice ni se promedian riesgos distintos. Las columnas corresponden a `<25 %`, `25–75 %` y `>75 %` de población en localidades pequeñas. Los cortes demográficos son decisiones editoriales explícitas, no categorías INEGI.

La proporción de cada barra es `municipios_alta_muy_alta / municipios_del_grupo * 100`. Los denominadores están impresos. Las clases oficiales de vulnerabilidad no son probabilidades ni estimaciones de daños.

## Cartografía y validación

Proyección cónica equivalente Albers con paralelos 17.5°/29.5°, meridiano central −102°, origen 12°, WGS84. Se usa para presentar territorio; el tamaño municipal no interviene en las barras. El recuadro muestra un detalle ampliado del centro-sur. Los límites estatales se disuelven a partir de los municipios del mismo corte.

Se repararon 37 geometrías inválidas con `make_valid` después de la simplificación del servicio. Se conservaron las 2,469 filas y sus atributos. No se usaron las geometrías reparadas para estimar áreas o exposición. El script verifica geometrías válidas y no vacías antes de dibujar. La imagen fue inspeccionada visualmente y se ejecutó el pipeline final completo con sus fuentes cacheadas.

## Límites de interpretación

- Estudio transversal y ecológico: no compara individuos rurales y urbanos dentro de cada municipio.
- Se elige una amenaza; las conclusiones no se generalizan automáticamente a sequía, calor, ciclones o cambio climático en conjunto.
- El índice integra exposición, sensibilidad y capacidad adaptativa según el enfoque del INECC. Su relación con ruralidad no identifica un efecto causal separado de sus componentes.
- Una categoría municipal no describe la situación de cada localidad o vivienda del polígono.
- Las barras no miden pérdidas realizadas, mortalidad, población inundada ni atribución antropogénica.
- La cobertura completa elimina este problema concreto de selección de municipios, pero no elimina errores de medición, incertidumbre de los insumos o dependencia espacial.
- La ficha de la capa declara licencia `not_specified`. Se atribuyen las instituciones y se preservan los originales públicos; no se afirma una licencia abierta concreta ni se relicencian sus datos.

## Lectura mínima

IPCC AR6 WGII, resumen B.2.4–B.2.5 y capítulo 6, §6.2.3: vulnerabilidad rural y urbana diferenciada.

https://www.ipcc.ch/report/ar6/wg2/chapter/summary-for-policymakers/

https://www.ipcc.ch/report/ar6/wg2/chapter/chapter-6/
