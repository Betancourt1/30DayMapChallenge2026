# Día 19 · El olor del agua

El [PNG](mapa-mal-olor.png) y el [script](mapa.py) conservan los bytes del ZIP original. El PNG ya se puede abrir en la Mac.

El script original se escribió en Windows y no se volvió a ejecutar. Para regenerar sin sobrescribir el PNG, trabaja en una copia y ajusta:

- El input al GeoJSON ya presente en `day03/day03/otra-data/defensadelagua-reportes.geojson` (ruta desde la raíz del repo).
- Las fuentes Arial y Georgia a sus archivos en la Mac. El original busca en `C:/Windows/Fonts/`.
- La salida a un nombre distinto para conservar la imagen original.

El script usa Pillow e Internet para descargar teselas del mapa base de Esri. Verifica también la licencia y privacidad de los datos antes de compartirlos.
