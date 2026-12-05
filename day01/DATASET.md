# Una biblioteca, un punto — dataset SIC/RNBP

Dataset preparado para **Day 01 — Points**. No es un mapa terminado ni un
censo de todas las bibliotecas del país.

## Snapshot construido

- **Fuente:** Secretaría de Cultura, Sistema de Información Cultural / Red
  Nacional de Bibliotecas Públicas.
- [Página de descarga](https://sic.cultura.gob.mx/datos.php?table=rnbp).
- [CSV original](https://sic.cultura.gob.mx/opendata/d/0_rnbp_directorio.csv).
- **Adquirido:** 2026-11-01, 21:10:22 UTC.
- **Original:** 2,311,425 bytes, decodificación estricta cp1252.
- **SHA-256:** `3f7262609a4d28fae7ead49e3a4074121f73a3005930964ab593c0acf2f858ff`.
- **Registros e IDs distintos:** 7,476; ningún ID repetido.
- **Registros cartografiables:** 7,464 (99.84% de la descarga).
- **En revisión:** 12 (0.16%), todos con coordenadas `(0, 0)`.
- **Entidades representadas:** 32. Es cobertura del directorio, no prueba de
  exhaustividad ni de operación actual de cada biblioteca.
- **Posiciones distintas cartografiables:** 7,436.
- **Coordenadas compartidas:** 25 grupos que reúnen 53 registros, conservados y
  marcados con alerta. No se han desplazado ni fusionado.
- **Modificación de registros:** del 2022-01-07 al 2023-03-23; no son fechas de
  verificación en campo ni acreditan actualidad en 2026.

Los 12 registros en revisión se distribuyen en **Sinaloa (10), Morelos (1) y
Coahuila de Zaragoza (1)**. Sus datos originales se conservan en `revision.csv`.

Estos números describen este snapshot. Una descarga futura puede cambiar;
`data/processed/manifest.json` contiene los resultados de la última construcción
local y los hashes de sus cuatro archivos de datos. Este documento no se
actualiza automáticamente al refrescar la fuente.

## Archivos

- [`data/processed/bibliotecas.csv`](data/processed/bibliotecas.csv): subconjunto
  que pasa controles automáticos; UTF-8 con BOM.
- [`data/processed/bibliotecas.geojson`](data/processed/bibliotecas.geojson): los
  mismos 7,464 registros, con geometría Point e ID SIC como identificador.
- [`data/processed/registros.csv`](data/processed/registros.csv): auditoría de
  todos los registros, incluidos los 12 casos de revisión.
- [`data/processed/revision.csv`](data/processed/revision.csv): solo los casos
  separados, con motivos explícitos.
- [`data/processed/manifest.json`](data/processed/manifest.json): procedencia,
  hashes, criterios, supuestos, balance por entidad y grupos coincidentes.
- `data/raw/0_rnbp_directorio.csv` y su `.provenance.json`: original y evidencia
  de adquisición, ignorados por Git. Requieren respaldo separado para conservar
  exactamente el snapshot fuera de este workspace.

No se exportan correos ni teléfonos: no son necesarios para el mapa.

## Guía de campos

- `registro_csv`: ordinal del registro de origen, empezando en 1 y sin contar
  encabezado; no es número de línea física, pues puede haber campos multilínea.
- `id_sic`: identidad del registro; `numero_coleccion`: número publicado. Ambos
  se conservan como texto; no se interpretan como cantidades.
- `biblioteca`: nombre normalizado, sin entidades HTML.
- `estado`, `municipio`, `localidad` y sus IDs: valores publicados, sin
  conciliación con catálogos externos. `localidad` puede contener etiquetas
  genéricas como “Total del Municipio”; no se considera una sede verificada.
  Los IDs administrativos no se convierten en claves geográficas compuestas.
- `domicilio`, `colonia`, `codigo_postal`, `adscripcion`: atributos publicados,
  sin verificación postal o institucional. Importar códigos e IDs como texto
  en hojas de cálculo para evitar conversiones automáticas.
- `fecha_fundacion`, `fecha_modificacion_registro`: texto de la fuente, sin
  interpretar fechas centinela o faltantes como fechas reales de apertura.
- `fuente`: enlace original a la ficha SIC; no se han consultado fichas individuales.
- `longitud_original`, `latitud_original`: cadenas originales, incluso si son
  vacías o inválidas. `longitud`, `latitud`: representación numérica, vacía si
  no puede convertirse a valores finitos. No se invierten ejes ni se redondea
  deliberadamente; el valor numérico usa precisión de coma flotante de Python.
- `estado_calidad`: `cartografiable` o `revision`; no es una evaluación de calidad
  del servicio ni una certificación de precisión geográfica.
- `motivos_revision`: códigos separados por `;` (coordenadas ausentes, no
  numéricas, no finitas, fuera del rango mundial, cero, fuera de la envolvente;
  identidad/nombre ausentes o ID duplicado).
- `alertas`: advertencias separadas por `;`, como `coordenada_compartida`.
- `registros_misma_coordenada`: cantidad de registros cartografiables en la
  misma coordenada numérica; 0 en los casos de revisión, no un recuento físico.

## Criterios y límites

La envolvente de control es longitud **−119 a −86** y latitud **14 a 33.5**,
inclusive. Es un filtro amplio, **no una frontera de México**. No detecta todos
los puntos en el mar, fuera del municipio declarado o ubicados en centroides.

El GeoJSON supone **WGS84, longitud primero y latitud después (OGC:CRS84)**.
Este supuesto no está confirmado mediante metadatos CRS del SIC. La licencia
específica de reutilización también queda pendiente de verificar. Ambos puntos
deben resolverse antes de presentar el mapa como listo para publicación.

No hubo geocodificación, corrección, intercambio de ejes, redondeo deliberado,
jitter, eliminación por coordenada compartida ni imputación de ubicaciones.
El contrato de transformación y la razón de estas decisiones viven en
[SPEC.md](SPEC.md). La construcción conserva auditoría y advertencias incluso
si una futura fuente válida no aporta ningún punto cartografiable.

## Reproducción

```sh
# Usa la caché local verificada; no accede a la red.
uv run --locked python day01/build_dataset.py

# Si falta el original, adquisición explícita; la fuente puede haber cambiado.
uv run --locked python day01/prepare_data.py --download --source libraries
uv run --locked python day01/build_dataset.py

# Fuente local: retener el original por separado y declarar su codificación.
uv run --locked python day01/build_dataset.py --csv /ruta/fuente.csv --encoding cp1252 --out /ruta/derivados

uv run --locked python -m unittest discover -s tests -v
```

Repetir el constructor con los mismos bytes, codificación y generador produce
los mismos cuatro archivos de datos; la fecha de construcción del manifiesto
cambia. El constructor no descarga ni reemplaza su fuente. Verificar los hashes
del manifiesto antes de usar salidas de una ejecución interrumpida.

## Verificación realizada

- Suite de pruebas del proyecto: **49 pasan**, incluidos aislamiento de entry points,
  codificación, coordenadas inválidas, IDs conflictivos, coordenadas coincidentes,
  fuente no sobrescribible por alias y auditoría sin puntos cartografiables.
- Cotejo automatizado de los **7,476 registros** contra el CSV original: campos
  seleccionados y cadenas originales de coordenadas conservados.
- Paridad de **7,464 registros CSV/GeoJSON**, sin cambio de coordenadas numéricas;
  12 casos de revisión y balances de las 32 entidades comprobados.
- Hashes de fuente, generador y cuatro salidas comprobados.
- Reconstrucción desde otro directorio: los cuatro archivos de datos resultaron
  idénticos por hash. La fuente quedó intacta.
- `map.py --check` pasa. El código del diseño 05 se conserva en `map.py` y
  permite generar HTML/SVG offline desde los derivados verificados. Se
  conserva el PNG solicitado en `bibliotecas.png`; no se conservan HTML
  intermedios ni variantes descartadas.

Estas verificaciones prueban consistencia de la transformación, no la realidad
geográfica ni la operación de las bibliotecas.
