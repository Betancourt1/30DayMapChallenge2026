# Viajes en bicicleta · Guadalajara · Septiembre 2026

Mapa interactivo de Kepler.gl y video de la evolución horaria de los viajes,
construidos a partir de `datos/datos_abiertos_2026_09.csv`.

## Entregables

| Archivo | Descripción |
| --- | --- |
| `mapa_viajes.html` | Mapa interactivo de Kepler.gl (arcos OD + puntos de origen y destino). |
| `video_viajes_por_hora.mp4` | Video 2560×1440, 30 fps, H.264, 33 s, perspectiva 3D y giro continuo de 90 grados. |

### Mapa interactivo

Abre `mapa_viajes.html` en un navegador. Necesita conexión a internet porque
Kepler.gl se carga desde un CDN y el basemap (Carto *dark-matter*) se descarga
en línea.

Controles:

- **Línea de tiempo inferior**: desliza para elegir la hora (00–23).
- **Botón ▶ / ❚❚**: recorre el día automáticamente.
- **Panel de capas** (izquierda): visibilidad, colores y tamaños de las tres capas.
- **Tooltips**: pasa el cursor sobre un arco o un punto para ver estación,
  viajes, hora y distancia.

Colores:

- Cian `#00e5ff`: estaciones de **origen**.
- Magenta `#ff4fa3`: estaciones de **destino**.
- Degradado cian → magenta: **arco origen → destino**.

### Video

`video_viajes_por_hora.mp4` recorre el servicio de 05:00 a 01:00, pasando
por medianoche. Omite las horas 02:00 a 04:00 sin viajes. La cámara gira
90 grados sobre el mapa inclinado, con arcos elevados y transparentes.
La interfaz compacta muestra hora, viajes, leyenda y progreso sin paneles.

## Datos

- Fuente: `datos/datos_abiertos_2026_09.csv` (codificación **cp1252**).
- 490,056 filas originales; 758 duplicados exactos eliminados.
- **489,298 viajes** únicos, **17,395 usuarios**, **468 estaciones**.
- Periodo: 2026-09-01 a 2026-09-30.
- Hora 18:00 es la punta del día con 43,254 viajes.
- Las horas 02:00, 03:00 y 04:00 no tienen viajes registrados.

Para que el mapa sea legible, solo se dibujan flujos origen–destino con
**≥ 4 viajes en esa hora**: 30,252 arcos que cubren el **43.6 %** de los viajes.
Los puntos de origen y destino sí usan todos los viajes.

## Estructura

```
datos/
  datos_abiertos_2026_09.csv     Datos originales
datos_procesados/
  arcos_hora.csv                 Flujos OD agregados por hora (30,252 filas)
  origenes_hora.csv              Estaciones de origen por hora (9,078 filas)
  destinos_hora.csv              Estaciones de destino por hora (9,084 filas)
  resumen_horas.csv              Totales de viajes por hora
  metadatos.json                 Totales, cobertura y conteos por hora
scripts/
  preparar_datos.py              Limpieza y agregación
  generar_mapa.py                Configuración de Kepler.gl y HTML
  generar_video.py               Captura de frames y codificación MP4
video_frames/
  raw/                           Capturas crudas del mapa (sin overlays)
  final/                         Frames con título, leyenda y progreso
  contact_sheet.png              Rejilla 4×6 para revisión rápida
mapa_viajes.html
video_viajes_por_hora.mp4
```

## Dependencias

- Python 3.12
- `keplergl==0.4.0`
- `playwright` (usa Chrome instalado, canal `chrome`)
- `pandas`, `numpy`, `Pillow`
- `ffmpeg` en el `PATH`
- Google Chrome instalado

Instalación:

```powershell
python -m pip install "keplergl==0.4.0" playwright pandas numpy Pillow
```

## Regenerar

Ejecutar en este orden desde la raíz del proyecto:

```powershell
python scripts\preparar_datos.py
python scripts\generar_mapa.py
python scripts\generar_video.py
```

`generar_video.py` tarda unos minutos: abre Chrome headless, captura cada fotograma del giro a 30 fps
y codifica el MP4. Los frames intermedios quedan en `video_frames/`.

## Notas técnicas

- El HTML expone `window.__store` y `window.__kepler` para que el control de
  hora despache `setFilter(0, "value", [h, h])` sobre los tres datasets.
- El mapa usa `centerMap: false` para que Kepler no reemplace el zoom inicial.
- En la configuración V1 de Kepler, `visualChannels` va como hermano de
  `config`, no dentro de él.
- El orden de capas es `destinos_puntos`, `origenes_puntos`, `flujos_od`:
  en Kepler el primer layer de la lista se dibuja encima.

El video utiliza cámara inclinada a 55 grados, arcos elevados con opacidad 0.22,
giro de -35 grados a 55 grados y captura a doble densidad. Codificación H.264 CRF 16.

Vista previa de un solo fotograma: `python scripts/generar_video.py --preview`.
Salida: `video_frames/preview.png`. El recorrido va de 05:00 a 01:00,
pasando por medianoche y omitiendo las horas 02:00 a 04:00 sin viajes.

### Video con datos por fotograma

El video usa 990 intervalos uniformes entre 05:00 y 02:00 del dia siguiente
(76.36 segundos por frame; 33 s a 30 fps). Los viajes se agrupan por hora
del dia durante septiembre, usando la precision de un minuto de la fuente.
Cada viaje pertenece a un solo intervalo; se incluyen todos los flujos,
sin el umbral horario del mapa interactivo. Los CSV de `datos_procesados/frames/`
conservan los nombres de columnas por compatibilidad: `Hora` es el indice
de fotograma (0 a 989), no una hora.

```powershell
python scripts/preparar_datos.py --frames
python scripts/generar_mapa.py --frames
python scripts/generar_video.py
```
