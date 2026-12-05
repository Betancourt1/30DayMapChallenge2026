# Estrellas visibles por celda · versión parcial

Esta versión cumple los cambios de geometría por celda y escala logarítmica. Sigue usando el atlas de Falchi basado en VIIRS de 2014. **No implementa el modelo de iluminación de 2025**. El acceso al producto numérico anual de EOG solicitó autenticación y el repositorio alternativo de 2025 devolvió 403 durante la preparación.

`resultados/` contiene tres imágenes de 2000 × 2000 px, el mapa comparativo, un CSV y un NPZ para cada ciudad. Cada NPZ contiene matrices de porcentaje, número de estrellas visibles y número de estrellas de referencia. Las matrices tienen 80 × 80 celdas, posición y CRS figuran en `resultados/ejecucion.json`. No se aplican ponderaciones poblacionales.

## Ejecutar

Requiere Python 3.11 o 3.12, internet para la primera descarga y unos 5 GB de espacio. Los recortes territoriales ya se incluyen.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python mapa.py
python verificar.py
```

El script descarga el atlas original, que no se redistribuye en este paquete, y el catálogo Yale en `data/`. Para reutilizar las descargas de otra ejecución usa `python mapa.py --data-dir /ruta/a/datos`. Para actualizar los límites INEGI ejecuta `python preparar_limites.py` antes de volver a calcular. La actualización puede cambiar la edición descargada.

## Código

`mapa.py` prepara y lee insumos, convierte brillo a magnitud límite y escribe resultados. `geometria.py` calcula la posición estelar, la extinción y el denominador de referencia por celda. `diseno.py` dibuja los mapas y la escala logarítmica. `config.json` fija las coordenadas, fecha, altitud mínima y supuestos. `preparar_limites.py` descarga y recorta la cartografía. `METODOLOGIA.md` y `FUENTES.md` documentan modelo y fuentes.

La ventana de cada ciudad mide 80 × 80 km. Los polígonos y nombres son referencia contextual, no una agregación municipal. Los rótulos se seleccionan automáticamente para evitar colisiones. Se usa fuente monoespaciada.

## Escala

El color usa una escala logarítmica sobre los porcentajes entre 1 % y 100 %. Las etiquetas 1, 2, 5, 10, 20, 50 y 100 marcan valores de porcentaje, no su logaritmo. Los valores positivos menores a 1 % y los ceros se muestran en el color inferior fuera del rango de la escala. Valores sin datos aparecen en gris. Ninguna de las 19,200 celdas válidas en esta ejecución quedó por debajo de 1 %.

## Validación

Las cuatro comprobaciones de `verificar.py` verifican la conversión del brillo, monotonía y bordes del conteo. Además se compararon los conteos de esta edición contra transformaciones AltAz directas de Astropy en nueve celdas, en el centro y dos esquinas de cada ciudad. Ambos conteos, de visibles y de referencia, coincidieron en los nueve casos. Esto prueba la implementación numérica en esos puntos y no valida las predicciones frente a observaciones reales.
