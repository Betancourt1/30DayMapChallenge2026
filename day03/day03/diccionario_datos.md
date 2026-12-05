# Dataset de fichas de Inmuebles24

Generado por `scripts/extraer_datos.py` a partir de los HTML descargados en
`html_renderizado/html/`.

## Archivos

| Archivo | Descripción |
|---|---|
| `datos_fichas.csv` | Dataset tabular (UTF-8 con BOM, listo para Excel). |
| `datos_fichas.jsonl` | Mismo dataset en JSON Lines (un objeto por ficha). |
| `datos_fichas.geojson` | Puntos con las propiedades clave para mapear. |
| `resumen_extraccion.json` | Totales, cobertura por campo y conteo de alertas. |

## Ejecución

```powershell
pip install -r requirements.txt
python scripts/extraer_datos.py
```

Opciones útiles:

```powershell
python scripts/extraer_datos.py --workers 8
python scripts/extraer_datos.py --limite 100
python scripts/extraer_datos.py --salida-csv otro.csv --salida-jsonl otro.jsonl
```

Para regenerar el GeoJSON:

```powershell
python scripts/exportar_geojson.py
```

## Columnas

### Identificación
- `id_aviso`: ID del aviso en Inmuebles24.
- `codigo_aviso`: código corto del aviso.
- `url`, `archivo`: URL original y ruta del HTML.
- `estado_descarga`: `ok` o `no_encontrada` (HTTP 410).
- `http`: código HTTP de la descarga.
- `titulo_pagina`, `titulo_anuncio`: título de la página y título publicado.
- `tipo_anuncio`: `PROPERTY`, `DEVELOPMENT` o `UNIT`.
- `estado_anuncio`: `ONLINE` u `OFFLINE`.
- `tipo_propiedad`: tipo normalizado (Departamento, Casa, etc.).
- `tipo_propiedad_original`, `tipo_propiedad_id`: valores originales.
- `es_desarrollo`, `num_unidades`: indica si es un desarrollo y cuántas unidades tiene.
- `premium`, `reservado`, `duplicado`: banderas del aviso.

### Operación y precios
- `operacion`: `renta`, `venta`, `venta,renta`, etc.
- `precio`: precio principal numérico.
- `moneda`: moneda del precio principal (`MXN`, `USD`).
- `precio_texto`: texto original del precio (por ejemplo `MN 24,400`).
- `precio_renta`, `moneda_renta`: precio de renta.
- `precio_venta`, `moneda_venta`: precio de venta.
- `precio_desde`, `precio_hasta`: rango de precios en desarrollos.
- `precio_m2_renta`, `precio_m2_venta`: precio por m² construido.
- `mantenimiento_mxn`: cuota de mantenimiento mensual.
- `mantenimiento_incluido`: `True` si está incluido, `False` si hay cuota o el texto indica que no está incluido, vacío si no hay evidencia.

### Ubicación
- `direccion`: dirección publicada.
- `colonia`, `zona`, `ciudad`, `estado`, `pais`: jerarquía de ubicación.
- `latitud`, `longitud`: coordenadas decodificadas.
- `url_mapa`, `map_zoom`: mapa estático y zoom.
- `visibilidad_direccion`: visibilidad de la dirección (`EXACT`, etc.).

### Características
- `recamaras`, `banos`, `medios_banos`, `estacionamientos`.
- `m2_construccion`, `m2_lote`.
- `antiguedad_anios`: antigüedad declarada.
- `amueblado`: `True`, `False` o vacío si no se detecta.
- `caracteristicas`: características generales separadas por ` | `.
- `servicios_amenidades`: servicios y amenidades separados por ` | `.

### Anunciante
- `anunciante`, `anunciante_id`.
- `anunciante_tipo`: Particular, Inmobiliaria, Desarrollador u Otro.
- `anunciante_tipo_id`: ID original.
- `telefono`, `telefono_parcial`, `whatsapp`.

### Publicación y contenido
- `fecha_publicacion`: fecha ISO de publicación.
- `antiguedad_texto`, `dias_publicado`: texto original y días estimados.
- `vistas`: visitas si el sitio las expone.
- `num_fotos`, `foto_principal`.
- `descripcion`: descripción completa en texto plano.

### Diagnóstico
- `alertas`: valores atípicos separados por `;` (ver abajo).
- `error`: vacío si la ficha se parseó correctamente.

## Alertas

| Alerta | Significado |
|---|---|
| `precio_cero` | El aviso publica precio 0. |
| `precio_muy_bajo` | Precio menor a 1,000 (posible error de captura). |
| `posible_venta_como_renta` | Título de venta con precio de renta mayor a 1,000,000. |
| `posible_renta_como_venta` | Operación de venta con precio menor a 100,000. |
| `coordenada_fuera_jalisco` | Coordenada fuera del bounding box de Jalisco. |
| `m2_construccion_atipico` | Construcción menor a 10 m² o mayor a 1,000 m². |
| `estacionamientos_atipico` | Más de 20 estacionamientos. |
| `antiguedad_atipica` | Antigüedad mayor a 100 años. |
| `ficha_410` | La ficha respondió HTTP 410 al descargarse. |

Las alertas no corrigen los datos: solo marcan casos para revisión.
