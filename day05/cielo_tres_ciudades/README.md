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
| `diseno.py` | Diseño a sangre, paleta, fuente monoespaciada, límites y etiquetas. |
| `preparar_limites.py` | Descarga y recorte reproducible del Marco Geoestadístico. |
| `cartografia/*.geojson` | Recortes INEGI WGS84 con procedencia y huellas de los originales. |
| `resultados/guadalajara.png`, `monterrey.png`, `ciudad_de_mexico.png` | Mapas individuales de 2000 × 2000 píxeles. |
| `config.json` | Coordenadas de los centros, proyecciones, fecha y parámetros del modelo. |
| `METODOLOGIA.md` | Definición del porcentaje, ecuaciones, comparación y límites de interpretación. |
| `FUENTES.md` | Procedencia y condiciones comunicadas por los proveedores. |
| `verificar.py` | Verificaciones numéricas independientes de la descarga. |
| `requirements.txt` | Dependencias directas y rangos compatibles. |
| `VERSIONES.txt` | Versiones del entorno con el que se generaron los resultados entregados. |
| `resultados/comparacion.png` | Lámina comparativa de 3600 × 1200 píxeles. |
| `resultados/comparacion.pdf` | La misma composición con texto vectorial y capa ráster. |
| `resultados/resumen.csv` | Estadísticas descriptivas de las ventanas y sensibilidad del observador. |
| `resultados/ejecucion.json` | Configuración efectiva, georreferenciación y SHA-256 de los insumos utilizados. |

El ZIP entrega los resultados de la ejecución. El atlas y el catálogo se obtienen desde sus proveedores al reproducirla. El README del atlas advierte restricciones de redistribución de los archivos originales y uso comercial. Se incluyen sus enlaces y atribuciones en FUENTES.md.

## Diseño propuesto

Tres mapas cuadrados de 80 × 80 km, a sangre. El campo geográfico ocupa toda la imagen. Cabecera, escala y leyenda se superponen con fondos de transparencia gradual, sin márgenes externos. Toda la tipografía es DejaVu Sans Mono, incluida con Matplotlib. La paleta secuencial pasa de azul oscuro a verde y arena para un rango común de 0 a 100 %. Los valores ausentes aparecen grises.

Se añaden límites geoestadísticos municipales y de alcaldías de INEGI, diciembre de 2025. Las demarcaciones vecinas también aparecen donde intersectan la ventana. Los nombres se sitúan en puntos interiores de sus polígonos y se seleccionan para evitar colisiones. Algunos nombres largos se abrevian. Las líneas muestran todas las divisiones incluidas, aunque su nombre pueda omitirse por falta de espacio. El norte indicado es de cuadrícula UTM.

Las ventanas están centradas aproximadamente en la Catedral de Guadalajara, la Macroplaza de Monterrey y el Zócalo de Ciudad de México. Los límites se usan como contexto geográfico. El cálculo de porcentajes sigue evaluándose por celda.

Los recortes INEGI se incluyen para reproducir el diseño sin nuevas descargas territoriales. Para actualizarlos ejecuta `python preparar_limites.py` y después `python mapa.py`. La actualización conserva metadatos y huellas de las fuentes del servicio, cuya edición podría cambiar. Para reproducir exactamente esta entrega utiliza los recortes incluidos.

Las medianas del CSV describen todas las celdas válidas de cada ventana. No están ponderadas por habitantes ni restringidas al área construida. No permiten inferir la experiencia de la persona promedio de cada ciudad.

## Cambios habituales

Edita `utc` para escoger otro instante, `min_altitude_deg` entre 60 y menos de 90 para modificar la región celeste, `extinction_mag` para explorar transparencia atmosférica y `natural_mcd_m2` para modificar el fondo natural. El diseño tiene fijadas ventanas de 80 km y celdas de 1 km. Cambiar esos tamaños requiere adaptar también las extensiones y textos de `diseno.py`.

Para reemplazar el catálogo con otra descarga conserva la estructura del JSON, incluyendo `RA`, `Dec` y `V`. El registro de SHA-256 permite detectar cambios respecto a los insumos utilizados en la entrega. La URL del espejo apunta a su rama principal y puede cambiar en el futuro. Una reproducción exacta requiere conservar localmente los insumos con las huellas registradas.
