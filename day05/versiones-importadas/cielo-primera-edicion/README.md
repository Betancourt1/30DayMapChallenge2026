# El cielo que alcanzamos a ver

Proyecto del 30 Day Map Challenge, día 5, Sight. Compara la fracción estimada de estrellas visibles a simple vista en Guadalajara, Monterrey y Ciudad de México mediante tres mapas con la misma escala espacial y cromática.

El ZIP contiene código ejecutable y documentado, configuración, metodología, fuentes, una comparación PNG/PDF calculada con datos reales, resumen CSV, trazabilidad y comprobaciones numéricas. El periodo de contaminación lumínica corresponde a 2014, publicado en el atlas de 2016. La fecha astronómica escogida es el 5 de noviembre de 2026 a las 22 horas del centro de México, equivalente al 6 de noviembre a las 04 UTC. Se suprime la contribución lunar para construir un escenario comparable. La imagen representa un modelo histórico bajo condiciones idealizadas.

## Ejecución local

Requiere Python 3.11 o 3.12, acceso a internet en la primera ejecución y aproximadamente 5 GB libres. En macOS, desde Terminal, entra al directorio descomprimido y ejecuta lo siguiente.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python mapa.py
```

En Windows activa el entorno con `.venv\Scripts\activate`. La primera ejecución descarga alrededor de 653 MiB del atlas y 1 MB del catálogo. El archivo TIFF descomprimido ocupa aproximadamente 2.8 GiB. Las siguientes ejecuciones reutilizan `data/`. Se extraen únicamente el TIFF y el README del proveedor.

Para utilizar insumos descargados previamente o escribir en otra carpeta puedes ejecutar lo siguiente.

```bash
python mapa.py --config config.json --data-dir /ruta/a/datos --output resultados_nuevos
python verificar.py
```

`--data-dir` debe contener `World_Atlas_2015.tif` o el ZIP oficial, y opcionalmente `bsc5-short.json`. Si falta un insumo se descarga automáticamente. No ejecutes dos procesos sobre el mismo directorio de datos al mismo tiempo. Si una descarga se interrumpe, vuelve a ejecutar. Los archivos `.part` se sobrescriben y solo se promueven a definitivos después de terminar. Si el archivo definitivo está corrupto, elimínalo y repite la descarga.

## Entregables

| Archivo | Contenido |
| --- | --- |
| `mapa.py` | Flujo de descarga, lectura, cálculo y visualización. Cada función tiene documentación de propósito y supuestos. |
| `config.json` | Coordenadas de los centros, proyecciones, fecha y parámetros del modelo. |
| `METODOLOGIA.md` | Definición del porcentaje, ecuaciones, comparación y límites de interpretación. |
| `FUENTES.md` | Procedencia y condiciones comunicadas por los proveedores. |
| `verificar.py` | Verificaciones numéricas independientes de la descarga. |
| `requirements.txt` | Dependencias directas y rangos compatibles. |
| `VERSIONES.txt` | Versiones del entorno con el que se generaron los resultados entregados. |
| `resultados/comparacion.png` | Lámina comparativa de 3200 × 1600 píxeles. |
| `resultados/comparacion.pdf` | La misma composición con texto vectorial y capa ráster. |
| `resultados/resumen.csv` | Estadísticas descriptivas de las ventanas y sensibilidad del observador. |
| `resultados/ejecucion.json` | Configuración efectiva, georreferenciación y SHA-256 de los insumos utilizados. |

El ZIP entrega los resultados de la ejecución. El atlas y el catálogo se obtienen desde sus proveedores al reproducirla. El README del atlas advierte restricciones de redistribución de los archivos originales y uso comercial. Se incluyen sus enlaces y atribuciones en FUENTES.md.

## Diseño propuesto

Tres paneles de 80 × 80 km con el centro urbano marcado, norte de cuadrícula, coordenadas relativas en kilómetros y barra de escala. Las ventanas incluyen periferias y áreas rurales. La escala cividis común va de 0 a 100 %, con fondo oscuro y valores altos más claros. El gris identifica datos ausentes. Se conservan las celdas visibles para representar la resolución del insumo.

El título es «El cielo que alcanzamos a ver». La leyenda especifica «Estrellas visibles respecto al cielo oscuro de referencia (%)». El pie declara periodo, fuentes, fecha geométrica y condiciones. Esta edición prioriza la comparación de tres regiones del mismo tamaño. Los bordes de cada panel son ventanas analíticas centradas aproximadamente en la Catedral de Guadalajara, la Macroplaza de Monterrey y el Zócalo de Ciudad de México. Los límites administrativos metropolitanos no intervienen en el cálculo.

Las medianas del CSV describen todas las celdas válidas de cada ventana. No están ponderadas por habitantes ni restringidas al área construida. No permiten inferir la experiencia de la persona promedio de cada ciudad.

## Cambios habituales

Edita `utc` para escoger otro instante, `min_altitude_deg` entre 60 y menos de 90 para modificar la región celeste, `extinction_mag` para explorar transparencia atmosférica y `natural_mcd_m2` para modificar el fondo natural. El diseño tiene fijadas ventanas de 80 km y celdas de 1 km. Cambiar esos tamaños requiere adaptar también los ejes y textos de `draw_map`.

Para reemplazar el catálogo con otra descarga conserva la estructura del JSON, incluyendo `RA`, `Dec` y `V`. El registro de SHA-256 permite detectar cambios respecto a los insumos utilizados en la entrega. La URL del espejo apunta a su rama principal y puede cambiar en el futuro. Una reproducción exacta requiere conservar localmente los insumos con las huellas registradas.
